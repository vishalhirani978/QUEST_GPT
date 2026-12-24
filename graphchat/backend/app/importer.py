"""Load data\\csv into Neo4j. Preview by default; use --apply to write."""
import csv, getpass, json, re, sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import db

ROOT = Path(__file__).resolve().parents[2]
CSV_DIR = ROOT / "data" / "csv"
ERRORS = ROOT / "data" / "staging" / "import_errors.csv"
INT_PROPS = {"semester_number", "credit_hours", "year"}

# Used only to seed the registry. After that, the registry in Neo4j rules.
RELATIONS = {
    "WORKS_IN": (["Professor"], ["Department"]),
    "STUDIES": (["Batch"], ["Course"]),
    "TEACHES": (["Professor"], ["Course"]),
    "SCHEDULED_AT": (["Course"], ["TimeSlot"]),
    "HELD_IN": (["TimeSlot"], ["Room"]),
    "PROVIDES": (["University"], ["Portal", "LibraryResource"]),
    "HAS_OFFICE": (["University"], ["Office"]),
    "FOCUSES_ON": (["Laboratory"], ["ResearchArea"]),
    "RECEIVED": (["Department", "University"], ["Achievement"]),
    "HAS_DEPARTMENT": (["University"], ["Department"]),
    "RESEARCHES": (["Professor"], ["ResearchArea"]),
}

def safe(name):
    """Labels go into the query text, so allow plain names only."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
        raise ValueError(f"Unsafe name: {name}")
    return name

def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def clean(row):
    props = {}
    for key, value in row.items():
        value = (value or "").strip()
        if not key or not value:
            continue
        if key == "aliases":
            props[key] = [a.strip() for a in value.split("|") if a.strip()]
        elif key in INT_PROPS and value.isdigit():
            props[key] = int(value)
        else:
            props[key] = value
    return props

def bad_source(p):
    if not p.get("source"):
        return "missing source"
    try:
        date.fromisoformat(p.get("verified_date", ""))
    except ValueError:
        return "bad verified_date"

def prepare():
    nodes, rels, errors, ids = {}, {}, [], {}
    for path in sorted(CSV_DIR.glob("nodes_*.csv")):
        label = safe(path.stem[len("nodes_"):])
        nodes[label] = []
        for line, row in enumerate(read(path), start=2):
            p = clean(row)
            why = bad_source(p)
            if not p.get("id") or not p.get("name"):
                why = "missing id or name"
            elif p["id"] in ids:
                why = "duplicate id"
            if why:
                errors.append((path.name, line, why))
            else:
                ids[p["id"]] = label
                nodes[label].append(p)

    for path in sorted(CSV_DIR.glob("rels_*.csv")):
        rtype = safe(path.stem[len("rels_"):])
        if rtype not in RELATIONS:
            errors.append((path.name, 1, "unknown relation type"))
            continue
        sources, targets = RELATIONS[rtype]
        rels[rtype] = []
        for line, row in enumerate(read(path), start=2):
            p = clean(row)
            a, b = p.pop("from_id", None), p.pop("to_id", None)
            why = bad_source(p)
            if a not in ids or b not in ids:
                why = "endpoint not found"
            elif ids[a] not in sources or ids[b] not in targets:
                why = f"type not allowed: {ids[a]} -> {ids[b]}"
            if why:
                errors.append((path.name, line, why))
            else:
                rels[rtype].append({"a": a, "b": b, "props": p,
                                    "kind": p.get("kind", "")})
    return nodes, rels, errors

def audit(tx, target, before, after):
    tx.run("""CREATE (:_AuditLog {user:$user, time:$time, action:'import',
              target:$target, before:$before, after:$after})""",
           user=getpass.getuser(), time=datetime.now(timezone.utc).isoformat(),
           target=target, before=json.dumps(before), after=json.dumps(after))

def load_nodes(tx, label, rows):
    count = f"MATCH (n:`{label}`) RETURN count(n) AS c"
    before = tx.run(count).single()["c"]
    tx.run(f"""UNWIND $rows AS row
               MERGE (n:Entity {{id: row.id}})
               SET n:`{label}`, n += row""", rows=rows)
    props = sorted({k for r in rows for k in r})
    # ON CREATE only: a re-import must not undo admin changes
    tx.run("""MERGE (t:_EntityType {name:$name})
              ON CREATE SET t.properties=$props, t.aliases=[], t.status='active'""",
           name=label, props=props)
    after = tx.run(count).single()["c"]
    audit(tx, label, {"count": before}, {"count": after})

def load_rels(tx, rtype, rows):
    count = f"MATCH ()-[r:`{rtype}`]->() RETURN count(r) AS c"
    before = tx.run(count).single()["c"]
    # TEACHES can link the same pair twice (theory and lab)
    key = "{kind: row.kind}" if rtype == "TEACHES" else ""
    tx.run(f"""UNWIND $rows AS row
               MATCH (a:Entity {{id: row.a}}), (b:Entity {{id: row.b}})
               MERGE (a)-[r:`{rtype}` {key}]->(b)
               SET r += row.props""", rows=rows)
    sources, targets = RELATIONS[rtype]
    props = sorted({k for r in rows for k in r["props"]})
    tx.run("""MERGE (t:_RelationType {name:$name})
              ON CREATE SET t.from_types=$src, t.to_types=$dst,
                  t.properties=$props, t.aliases=[], t.status='active'""",
           name=rtype, src=sources, dst=targets, props=props)
    after = tx.run(count).single()["c"]
    audit(tx, rtype, {"count": before}, {"count": after})
    return after

def main():
    nodes, rels, errors = prepare()
    print("PREVIEW")
    for name, rows in {**nodes, **rels}.items():
        print(f"  {name:18} {len(rows)}")
    print(f"Nodes: {sum(map(len, nodes.values()))}  "
          f"Relationships: {sum(map(len, rels.values()))}  Errors: {len(errors)}")
    ERRORS.parent.mkdir(parents=True, exist_ok=True)
    with open(ERRORS, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([("file", "line", "problem"), *errors])
    if errors:
        print(f"See {ERRORS}")
    if "--apply" not in sys.argv:
        print("Nothing written. Run again with --apply to load.")
        return
    try:
        with db.write_session() as s:
            s.run("CREATE CONSTRAINT entity_id IF NOT EXISTS "
                  "FOR (n:Entity) REQUIRE n.id IS UNIQUE").consume()
            for label, rows in nodes.items():
                s.execute_write(load_nodes, label, rows)
            for rtype, rows in rels.items():
                stored = s.execute_write(load_rels, rtype, rows)
                if stored != len(rows):
                    print(f"  note: {rtype}: {len(rows)} rows, {stored} stored")
        print("LOADED")
    finally:
        db.close()

if __name__ == "__main__":
    main()