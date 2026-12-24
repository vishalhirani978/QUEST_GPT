# GraphChat Phase 0 setup. Run from the folder where you want the project to live.
$root = Join-Path (Get-Location) "graphchat"

# 1. Folder layout
$dirs = @(
  "backend\app", "backend\tests", "frontend",
  "scraper", "data\raw", "data\csv", "eval"
)
foreach ($d in $dirs) { New-Item -ItemType Directory -Force -Path (Join-Path $root $d) | Out-Null }

function Write-File($relPath, $content) {
  $full = Join-Path $root $relPath
  Set-Content -Path $full -Value $content -Encoding UTF8
}

# 2. docker-compose.yml
Write-File "docker-compose.yml" @'
services:
  neo4j:
    image: neo4j:5-community
    container_name: graphchat-neo4j
    restart: unless-stopped
    ports:
      - "7474:7474"
      - "7687:7687"
    environment:
      NEO4J_AUTH: neo4j/${NEO4J_PASSWORD}
    volumes:
      - neo4j_data:/data
volumes:
  neo4j_data:
'@

# 3. .env.example
Write-File ".env.example" @'
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=change_me_please
LLM_PROVIDER=
LLM_API_KEY=
'@

# 4. .gitignore
Write-File ".gitignore" @'
.env
.venv/
__pycache__/
*.pyc
.pytest_cache/
data/raw/
'@

# 5. requirements.txt
Write-File "requirements.txt" @'
fastapi
uvicorn[standard]
neo4j
python-dotenv
requests
beautifulsoup4
pytest
'@

# 6. backend/app/config.py
Write-File "backend\app\config.py" @'
"""Settings loaded from the .env file in the project root."""
import os
from dotenv import load_dotenv

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")
'@

# 7. backend/app/db.py
Write-File "backend\app\db.py" @'
"""Neo4j connection with separate read and write sessions.
Neo4j Community has no user roles, so read-only is enforced by:
  (a) the chatbot only using read_session() (server refuses writes in read mode)
  (b) the validator (Phase 3) blocking write Cypher
Only the admin/import code may call write_session()."""
from neo4j import GraphDatabase, READ_ACCESS, WRITE_ACCESS
from app import config

_driver = GraphDatabase.driver(
    config.NEO4J_URI, auth=(config.NEO4J_USER, config.NEO4J_PASSWORD)
)

def read_session():
    return _driver.session(default_access_mode=READ_ACCESS)

def write_session():
    return _driver.session(default_access_mode=WRITE_ACCESS)

def close():
    _driver.close()
'@

# 8. backend/check_setup.py
Write-File "backend\check_setup.py" @'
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
'@

# 9. README
Write-File "README.md" "# GraphChat`n`nKnowledge Graph chatbot for QUEST.`n"

Write-Host ""
Write-Host "Project created at: $root" -ForegroundColor Green