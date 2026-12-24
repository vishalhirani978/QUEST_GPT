"""Phase 0 check: connection works, writer can write, reader is refused."""
import sys
sys.path.insert(0, "backend")
from app import db

ok = True

try:
    with db.read_session() as s:
        s.execute_read(lambda tx: tx.run("RETURN 1 AS n").single()["n"])
    print("PASS  connected to Neo4j")
except Exception as e:
    print("FAIL  cannot connect:", e)
    sys.exit(1)

try:
    with db.write_session() as s:
        s.execute_write(lambda tx: tx.run("CREATE (:SetupTest {ok: true})").consume())
        s.execute_write(lambda tx: tx.run("MATCH (n:SetupTest) DELETE n").consume())
    print("PASS  writer session can write")
except Exception as e:
    ok = False
    print("FAIL  writer could not write:", e)

try:
    with db.read_session() as s:
        s.execute_read(lambda tx: tx.run("CREATE (:SetupTest {ok: false})").consume())
    ok = False
    print("FAIL  reader session was allowed to write!")
    with db.write_session() as s:
        s.execute_write(lambda tx: tx.run("MATCH (n:SetupTest) DELETE n").consume())
except Exception as e:
    print("PASS  reader session refused a write:", type(e).__name__)

db.close()
print("\nPhase 0 OK" if ok else "\nPhase 0 has problems, see FAIL lines")
