"""Merge a duplicate professor. Preview by default; --apply writes."""
import csv, getpass, json, shutil, sys
from datetime import datetime, timezone
from pathlib import Path

from app import db

OLD = "prof-engr-atta-muhammad-muhammad-160"
KEEP = "prof-atta-muhammad-panhyar"
ROOT = Path(__file__).resolve().parents[1]
CSV_DIR = ROOT / "data" / "csv"


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def write(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def merge_nodes():
    path = CSV_DIR / "nodes_Professor.csv"
    fields, rows = read(path)
    by_id = {r["id"]: r for r in rows}
    if OLD not in by_id or KEEP not in by_id:
        sys.exit("Record not found. Already merged?")
    old, keep = by_id[OLD], by_id[KEEP]
    names = keep["aliases"].split("|") + [old["name"]] + old["aliases"].split("|")
    keep["aliases"] = "|".join(dict.fromkeys(n for n in names if n))
    # Fill only the gaps (email, profile link), never overwrite
    for key in fields:
        if key != "notes" and not keep[key]:
            keep[key] = old[key]
    keep["notes"] = f"Merged with website record; second source: {old['source']}"
    return path, fields, [r for r in rows if r["id"] != OLD]


def merge_rels():
    changes = []
    for path in CSV_DIR.glob("rels_*.csv"):
        fields, rows = read(path)
        if not any(OLD in (r["from_id"], r["to_id"]) for r in rows):
            continue
        # Existing links of the kept record come first, so they win
        rows.sort(key=lambda r: OLD in (r["from_id"], r["to_id"]))
        seen, result = set(), []
        for r in rows:
            for end in ("from_id", "to_id"):
                if r[end] == OLD:
                    r[end] = KEEP
            link = (r["from_id"], r["to_id"], r.get("kind", ""))
            if link not in seen:
                seen.add(link)
                result.append(r)
        changes.append((path, fields, result))
    return changes


def remove_old(tx):
    found = tx.run("MATCH (n:Entity {id:$id}) RETURN properties(n) AS p",
                   id=OLD).single()
    if not found:
        return
    tx.run("MATCH (n:Entity {id:$id}) DETACH DELETE n", id=OLD)
    tx.run("""CREATE (:_AuditLog {user:$user, time:$time, action:'merge',
              target:$target, before:$before, after:$after})""",
           user=getpass.getuser(), time=datetime.now(timezone.utc).isoformat(),
           target=OLD, before=json.dumps(found["p"], default=str),
           after=json.dumps({"merged_into": KEEP}))


changes = [merge_nodes()] + merge_rels()
for path, _, rows in changes:
    print(f"{path.name}: {len(rows)} rows after merge")

if "--apply" not in sys.argv:
    print("Preview only. Nothing changed.")
    sys.exit()

backup = ROOT / "data" / "backup" / datetime.now().strftime("%Y%m%d-%H%M%S")
backup.mkdir(parents=True)
for path, _, _ in changes:
    shutil.copy(path, backup)

try:
    with db.write_session() as s:
        s.execute_write(remove_old)
finally:
    db.close()

for change in changes:
    write(*change)
print("Merged. Backup saved in", backup)