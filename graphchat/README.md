# GraphChat

Knowledge Graph chatbot for QUEST (Quaid-e-Awam University of Engineering, Science & Technology, Nawabshah).

GraphChat answers questions about teachers, courses, batches, rooms, and class timings using facts stored in a Neo4j knowledge graph. The LLM writes a read-only Cypher query and phrases the answer from the returned rows; it does not supply outside knowledge.

See [DOCUMENTATION.md](DOCUMENTATION.md) for the full architecture, graph schema, data pipeline, and file map.

## Architecture

```
public QUEST website + AI Dept photographs/notes
        -> scraper/ + data/build_csv.py
        -> data/raw/ + data/staging/ + data/csv_photo_only/
        -> data/finalize_phase1.py  (exact-name merge, review files)
        -> data/csv/*.csv           (13 node + 11 relationship files)
        -> backend/app/importer.py  (preview by default; --apply writes)
        -> Neo4j 5 Community

frontend/index.html
   POST /chat -> backend/app/main.py -> backend/app/pipeline.py
                    |                     |         |
                    |                     |         +-> validator.py, prompts.py, schema_service.py
                    |                     +-> db.read_session() -> Neo4j
                    +-> llm.py -> OpenAI-compatible chat completions API
```

## Requirements

- Python 3 with `pip` and a virtual environment (`.venv/` is gitignored)
- Docker with Docker Compose (for Neo4j 5 Community)
- An OpenAI-compatible LLM endpoint (Groq, Gemini, Ollama, etc.)

Install dependencies:

```powershell
pip install -r requirements.txt
```

## Configuration

Copy `.env.example` to `.env` and set:

| Key | Purpose |
| --- | --- |
| `NEO4J_URI` | Bolt URI, default `bolt://localhost:7687` |
| `NEO4J_USER` | Neo4j user, default `neo4j` |
| `NEO4J_PASSWORD` | Neo4j password (also used by `docker-compose.yml`) |
| `LLM_BASE_URL` | Base URL of the OpenAI-compatible API (e.g. `https://api.groq.com/openai/v1`) |
| `LLM_API_KEY` | API key for that endpoint |
| `LLM_MODEL` | Model name to request |

`.env` is gitignored. Note that `.env.example` still lists `LLM_PROVIDER`; `llm.py` uses the three `LLM_*` keys above.

## Quick start

Run these from the `graphchat` folder unless noted.

1. Start Neo4j:

   ```powershell
   docker compose up -d
   ```

   Browser UI: `http://localhost:7474`, Bolt: `bolt://localhost:7687`.

2. Verify the database and read-only reader session:

   ```powershell
   python backend\check_setup.py
   ```

3. Preview the CSV import, then load the graph:

   ```powershell
   python backend\app\importer.py
   python backend\app\importer.py --apply
   ```

   Import problems are written to `data/staging/import_errors.csv`. Re-running `--apply` is safe (MERGE-based; registry and audit entries are preserved).

4. Run the API server from `backend/`:

   ```powershell
   cd backend
   uvicorn app.main:app --reload
   ```

5. Open `http://localhost:8000/` and ask a question, for example: *"Who teaches KRR in 24AI?"*

The UI sends `{question, session}` to `POST /chat` and displays the answer, its sources, and the generated Cypher query.

## Other commands

| Command (folder) | Purpose |
| --- | --- |
| `python sample_queries.py` (`backend/`) | 15 fixed read-query smoke tests against Neo4j |
| `python chat.py` (`backend/`) | Interactive terminal chat; `--demo` runs 5 sample questions with a 20 s pause |
| `python scraper\fetch_pages.py` | Fetch 23 public QUEST pages (robots.txt-aware, 3 s delay) into `data/raw/pages/` |
| `python scraper\fetch_teachers.py` | Fetch teacher list and profile pages into `data/raw/teachers/` (resumable) |
| `python scraper\parse_teachers.py` | Parse saved profiles into `data/staging/web_professors.csv`, `web_departments.csv`, `match_candidates.csv` |
| `python data\build_csv.py` | Build the 12 photo-derived CSVs from transcribed timetables and staff lists |
| `python data\finalize_phase1.py` | Merge photo and website data into the final `data/csv/` set plus review files |

## Data and safety notes

- `data/csv/` is the final import set: **947 nodes** across 13 labels and **1,217 relationships** across 11 types, each with `source` and `verified_date` provenance.
- Read-only access is enforced by `READ_ACCESS` sessions for chat plus a Cypher validator that rejects write keywords, procedures, comments, multi-statements, unlabelled matches, and internal registry/audit labels. Only `importer.py` and `check_setup.py` use write sessions.
- Staff email addresses are masked in chat responses except `info@quest.edu.pk` and `admissions@quest.edu.pk`; phone numbers are not collected from teacher profiles.
- Questions are limited to 300 characters and 10 requests per 60 seconds per browser tab; conversation history is kept in memory and resets on restart.
- `data/raw/` is gitignored; `eval/` is currently empty. Identity matches still needing human confirmation are listed in `data/staging/review_to_confirm.csv` and `data/staging/alias_collisions.csv`.
