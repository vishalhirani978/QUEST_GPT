"""Add, rename and retire entity types and relation types."""
import json
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app import db, schema_service
from app.admin_auth import require_admin

router = APIRouter(prefix="/admin/types")
TABLE = {"entity": "_EntityType", "relation": "_RelationType"}


class NewType(BaseModel):
    name: str
    properties: list[str] = []
    aliases: list[str] = []
    from_types: list[str] = []   # relation types only
    to_types: list[str] = []


class Rename(BaseModel):
    new_name: str


def safe(name):
    """Names go into query text, so allow plain names only."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", name) or name.lower() == "entity":
        raise HTTPException(400, f"Bad name '{name}'. Use letters, digits and _ only.")
    return name


def find(tx, kind, name):
    """Look up a type, ignoring capital letters."""
    rec = tx.run(f"MATCH (t:{TABLE[kind]}) WHERE toLower(t.name) = toLower($n) RETURN t",
                 n=name).single()
    return dict(rec["t"]) if rec else None


def active(tx, kind, name):
    t = find(tx, kind, name)
    if not t or t["name"] != name or t["status"] != "active":
        raise HTTPException(404, f"No active {kind} type called {name}")
    return t


def count(tx, kind, name):
    pattern = f"(x:`{name}`)" if kind == "entity" else f"()-[x:`{name}`]->()"
    return tx.run(f"MATCH {pattern} RETURN count(x) AS c").single()["c"]


def audit(tx, user, action, target, before, after):
    tx.run("""CREATE (:_AuditLog {user:$user, time:$time, action:$action,
              target:$target, before:$before, after:$after})""",
           user=user, time=datetime.now(timezone.utc).isoformat(), action=action,
           target=target, before=json.dumps(before), after=json.dumps(after))


def write(work, *args):
    """Run one change in one transaction, then refresh the chatbot's schema."""
    with db.write_session() as s:
        s.execute_write(work, *args)
    schema_service._cache["time"] = 0
    return {"ok": True}


def create_type(tx, user, kind, body):
    name = safe(body.name)
    old = find(tx, kind, name)
    if old and (old["status"] == "active" or old["name"] != name):
        raise HTTPException(409, f"'{old['name']}' already exists.")
    data = {"name": name, "status": "active", "aliases": body.aliases,
            "properties": [safe(p) for p in body.properties]}
    if kind == "relation":
        if not body.from_types or not body.to_types:
            raise HTTPException(400, "Give the 'from' and 'to' entity types.")
        for t in body.from_types + body.to_types:
            active(tx, "entity", t)
        data.update(from_types=body.from_types, to_types=body.to_types)
    tx.run(f"MERGE (t:{TABLE[kind]} {{name:$name}}) SET t += $data", name=name, data=data)
    audit(tx, user, "add_type", name, old, data)


def rename_type(tx, user, kind, name, new):
    before = active(tx, kind, name)
    safe(new)
    if find(tx, kind, new):
        raise HTTPException(409, f"'{new}' is already used.")
    if kind == "entity":
        tx.run(f"MATCH (n:`{name}`) SET n:`{new}` REMOVE n:`{name}`")
        tx.run("""MATCH (r:_RelationType)
                  SET r.from_types = [x IN r.from_types | CASE x WHEN $old THEN $new ELSE x END],
                      r.to_types = [x IN r.to_types | CASE x WHEN $old THEN $new ELSE x END]""",
               old=name, new=new)
    else:
        # Neo4j cannot rename a relationship, so copy it and delete the old one
        tx.run(f"""MATCH (a)-[r:`{name}`]->(b)
                   CREATE (a)-[n:`{new}`]->(b) SET n = properties(r) DELETE r""")
    tx.run(f"""MATCH (t:{TABLE[kind]} {{name:$old}})
               SET t.name = $new, t.aliases = coalesce(t.aliases, []) + $old""",
           old=name, new=new)
    audit(tx, user, "rename_type", name, before, {**before, "name": new})


def retire_type(tx, user, kind, name):
    before = active(tx, kind, name)
    used = count(tx, kind, name)
    if used:
        raise HTTPException(409, f"Blocked: {used} records still use {name}.")
    if kind == "entity":
        rels = tx.run("""MATCH (r:_RelationType {status:'active'})
                         WHERE $n IN r.from_types OR $n IN r.to_types
                         RETURN collect(r.name) AS names""", n=name).single()["names"]
        if rels:
            raise HTTPException(409, f"Blocked: retire these relation types first: {', '.join(rels)}")
    tx.run(f"MATCH (t:{TABLE[kind]} {{name:$n}}) SET t.status = 'retired'", n=name)
    audit(tx, user, "retire_type", name, before, {**before, "status": "retired"})


def check_kind(kind):
    if kind not in TABLE:
        raise HTTPException(404, "Unknown kind")


@router.get("")
def list_types(user: str = Depends(require_admin)):
    result = {}
    with db.read_session() as s:
        for kind, table in TABLE.items():
            rows = s.run(f"MATCH (t:{table} {{status:'active'}}) RETURN t ORDER BY t.name").value()
            result[kind] = [{**dict(t), "count": count(s, kind, t["name"])} for t in rows]
    return result


@router.post("/{kind}")
def add(kind: str, body: NewType, user: str = Depends(require_admin)):
    check_kind(kind)
    return write(create_type, user, kind, body)


@router.post("/{kind}/{name}/rename")
def rename(kind: str, name: str, body: Rename, user: str = Depends(require_admin)):
    check_kind(kind)
    return write(rename_type, user, kind, name, body.new_name)


@router.post("/{kind}/{name}/retire")
def retire(kind: str, name: str, user: str = Depends(require_admin)):
    check_kind(kind)
    return write(retire_type, user, kind, name)