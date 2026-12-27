"""Add, edit and delete facts (nodes and relationships)."""
import re
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import db
from app.admin_auth import require_admin
from app.admin_types import active, audit, safe, write

router = APIRouter()
PAGE = Path(__file__).resolve().parents[2] / "frontend" / "facts.html"
INT_PROPS = {"semester_number", "credit_hours", "year"}


class Node(BaseModel):
    type: str
    id: str = ""
    name: str
    aliases: list[str] = []
    source: str
    verified_date: str
    props: dict[str, str] = {}


class Link(BaseModel):
    type: str
    from_id: str
    to_id: str
    source: str
    verified_date: str
    props: dict[str, str] = {}


def check_proof(source, day):
    if not source.strip():
        raise HTTPException(400, "Source is required.")
    try:
        date.fromisoformat(day)
    except ValueError:
        raise HTTPException(400, "Date must be YYYY-MM-DD.")


def clean(props, allowed):
    """Only registered properties. An empty value removes the property."""
    out = {}
    for key, value in props.items():
        safe(key)
        if key not in allowed or key in {"id", "name", "aliases", "source", "verified_date"}:
            raise HTTPException(400, f"Property '{key}' is not defined for this type.")
        value = value.strip()
        out[key] = int(value) if key in INT_PROPS and value.isdigit() else value or None
    return out


def get_node(tx, node_id):
    rec = tx.run("MATCH (n:Entity {id:$id}) RETURN n, labels(n) AS labels", id=node_id).single()
    if not rec:
        raise HTTPException(404, f"No record with id {node_id}")
    label = next(x for x in rec["labels"] if x != "Entity")
    return dict(rec["n"]), label


def save_node(tx, user, body, new):
    kind = active(tx, "entity", body.type)
    check_proof(body.source, body.verified_date)
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Name is required.")
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    node_id = body.id.strip() or f"{body.type.lower()}-{slug}"
    before = None
    if new:
        if tx.run("MATCH (n:Entity {id:$id}) RETURN n", id=node_id).single():
            raise HTTPException(409, f"id '{node_id}' already exists. Use Edit.")
    else:
        before, label = get_node(tx, node_id)
        if label != body.type:
            raise HTTPException(400, f"That record is a {label}.")
    data = clean(body.props, kind.get("properties", []))
    data.update(id=node_id, name=name, aliases=body.aliases,
                source=body.source.strip(), verified_date=body.verified_date)
    tx.run(f"MERGE (n:Entity {{id:$id}}) SET n:`{body.type}`, n += $data",
           id=node_id, data=data)
    audit(tx, user, "add_fact" if new else "edit_fact", node_id, before, data)


def delete_node(tx, user, node_id):
    before, _ = get_node(tx, node_id)
    used = tx.run("MATCH (:Entity {id:$id})-[r]-() RETURN count(r) AS c", id=node_id).single()["c"]
    if used:
        raise HTTPException(409, f"Blocked: delete its {used} links first.")
    tx.run("MATCH (n:Entity {id:$id}) DELETE n", id=node_id)
    audit(tx, user, "delete_fact", node_id, before, None)


def save_link(tx, user, body):
    """Adds a link. If the same link exists, updates it."""
    rtype = active(tx, "relation", body.type)
    check_proof(body.source, body.verified_date)
    _, a = get_node(tx, body.from_id)
    _, b = get_node(tx, body.to_id)
    if a not in rtype["from_types"] or b not in rtype["to_types"]:
        raise HTTPException(400, f"{body.type} cannot link {a} to {b}.")
    data = clean(body.props, rtype.get("properties", []))
    data.update(source=body.source.strip(), verified_date=body.verified_date)
    # TEACHES can link the same pair twice (theory and lab)
    key = "{kind:$kind}" if data.get("kind") else ""
    match = f"MATCH (a:Entity {{id:$a}}), (b:Entity {{id:$b}}) "
    args = {"a": body.from_id, "b": body.to_id, "kind": data.get("kind")}
    old = tx.run(match + f"MATCH (a)-[r:`{body.type}` {key}]->(b) RETURN properties(r) AS p",
                 **args).data()
    tx.run(match + f"MERGE (a)-[r:`{body.type}` {key}]->(b) SET r += $data", data=data, **args)
    audit(tx, user, "edit_link" if old else "add_link",
          f"{body.from_id} {body.type} {body.to_id}", old[0]["p"] if old else None, data)


def delete_link(tx, user, rid):
    rec = tx.run("""MATCH (a)-[r]->(b) WHERE elementId(r) = $rid
                    RETURN a.id AS a, type(r) AS t, b.id AS b, properties(r) AS p""",
                 rid=rid).single()
    if not rec:
        raise HTTPException(404, "Link not found.")
    tx.run("MATCH ()-[r]->() WHERE elementId(r) = $rid DELETE r", rid=rid)
    audit(tx, user, "delete_link", f"{rec['a']} {rec['t']} {rec['b']}", rec["p"], None)


@router.get("/admin/facts")
def facts_page():
    return FileResponse(PAGE)


@router.get("/admin/api/nodes")
def search(type: str, q: str = "", user: str = Depends(require_admin)):
    with db.read_session() as s:
        active(s, "entity", type)
        rows = s.run(f"""MATCH (n:`{type}`) WHERE toLower(n.name) CONTAINS toLower($q)
                         RETURN properties(n) AS p ORDER BY n.name LIMIT 20""", q=q)
        return [r["p"] for r in rows]


@router.get("/admin/api/links")
def links(id: str, user: str = Depends(require_admin)):
    with db.read_session() as s:
        return s.run("""MATCH (n:Entity {id:$id})-[r]-()
                        RETURN elementId(r) AS rid, type(r) AS type,
                        startNode(r).id AS from_id, endNode(r).id AS to_id LIMIT 100""",
                     id=id).data()


@router.post("/admin/api/node")
def add_node(body: Node, user: str = Depends(require_admin)):
    return write(save_node, user, body, True)


@router.put("/admin/api/node")
def edit_node(body: Node, user: str = Depends(require_admin)):
    return write(save_node, user, body, False)


@router.delete("/admin/api/node")
def remove_node(id: str, user: str = Depends(require_admin)):
    return write(delete_node, user, id)


@router.post("/admin/api/link")
def add_link(body: Link, user: str = Depends(require_admin)):
    return write(save_link, user, body)


@router.delete("/admin/api/link")
def remove_link(rid: str, user: str = Depends(require_admin)):
    return write(delete_link, user, rid)