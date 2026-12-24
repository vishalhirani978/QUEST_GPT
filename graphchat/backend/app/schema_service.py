import time
from app import db

SKIP = {"id", "name", "aliases", "source", "verified_date", "notes", "email"}
_cache = {"time": 0, "text": ""}

def _values(s, pattern, prop):
    """Show real values only for small sets such as day or kind."""
    got = s.run(f"MATCH {pattern} WHERE x[$p] IS NOT NULL "
                "WITH DISTINCT x[$p] AS v LIMIT 9 RETURN collect(v) AS v",
                p=prop).single()["v"]
    return f"{prop} {got}" if len(got) <= 8 else prop

def get_schema():
    if time.time() - _cache["time"] < 60:   # new types show up within 1 minute
        return _cache["text"]
    lines = ["NODE TYPES (all have id, name, aliases list, source):"]
    with db.read_session() as s:
        for t in s.run("MATCH (t:_EntityType {status:'active'}) RETURN t").value():
            label = t["name"]
            props = [_values(s, f"(x:`{label}`)", p)
                     for p in t.get("properties", []) if p not in SKIP]
            if "email" in t.get("properties", []):
                props.append("email")
            ex = s.run(f"MATCH (x:`{label}`) RETURN x.id AS id, x.name AS name "
                       "LIMIT 1").single()
            sample = f" e.g. id={ex['id']}, name={ex['name']}" if ex else ""
            lines.append(f"{label} {props} aka {t.get('aliases', [])}{sample}")
        lines.append("RELATIONSHIPS (all have source):")
        for t in s.run("MATCH (t:_RelationType {status:'active'}) RETURN t").value():
            name = t["name"]
            props = [_values(s, f"()-[x:`{name}`]->()", p)
                     for p in t.get("properties", []) if p not in SKIP]
            lines.append(f"({'|'.join(t['from_types'])})-[:{name}]->"
                         f"({'|'.join(t['to_types'])}) {props} aka {t.get('aliases', [])}")
    _cache.update(time=time.time(), text="\n".join(lines))
    return _cache["text"]