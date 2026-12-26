# GraphChat — Project Documentation

## 1. Overview

GraphChat is a question-answering chatbot for QUEST (Quaid-e-Awam University of Engineering, Science & Technology, Nawabshah). Answers are generated from a Neo4j knowledge graph built from photographed AI Department timetables/staff lists, public `quest.edu.pk` pages, and teacher profile pages. The LLM is used only to translate a question into a read-only Cypher query and to phrase an answer from the returned rows; it is not a source of facts.

Root folder: `graphchat/`. Workspace parent contains `setup_phase0.ps1` (the Phase 0 skeleton generator), `README.md` (`# QUEST_GPT`), and `graphchat_phase1_data.zip`.

## 2. Architecture

```
quest.edu.pk (public pages)          AI Dept photos / handwritten notes
        |                                        |
  scraper/fetch_pages.py                   data/build_csv.py
  scraper/fetch_teachers.py                       |
  scraper/parse_teachers.py                       v
        |                                data/csv_photo_only/ (12 files, 258 rows)
        v                                        |
  data/raw/{pages,teachers,index.csv,links.csv}   |
        |                                        |
        +----------> data/finalize_phase1.py <----+
                     (exact-name merge, review/staging files)
                                |
                                v
                        data/csv/*.csv  (13 node + 11 rel files)
                                |
                                v
           backend/app/importer.py  (preview / --apply)
                                |
                                v
                   Neo4j 5 Community (docker-compose.yml)
        Entity nodes + typed labels + relationships + _EntityType/_RelationType/_AuditLog
                     ^                              |
                     | schema_service.py            | read_session()
                     |                              v
frontend/index.html --POST /chat--> backend/app/main.py --> backend/app/pipeline.py
                                                              |            |
                                                    validator.py        llm.py
                                                    prompts.py     (OpenAI-compatible API)
```

Runtime path of a question:
1. `frontend/index.html` generates a per-tab `session` id and POSTs `{question, session}` to `/chat` (`maxlength=300`).
2. `backend/app/main.py` validates the Pydantic `Question` model (1–2000 chars), strips the question, calls `pipeline.chat`, and catches all exceptions with a generic reply.
3. `pipeline.chat` enforces 1–300 chars and a per-session rate limit of 10 questions per 60 s, loads the last 6 turns of in-memory history, and fetches the schema from `schema_service.get_schema()` (60 s cache built from `_EntityType`/`_RelationType`).
4. `llm.ask(prompts.CYPHER + schema, history + question)` produces one Cypher statement or a `CLARIFY:` / `NONE` / `REFUSE` directive.
5. `validator.validate` blocks writes, comments, multi-statements, unlabelled matches, and internal node labels, and appends `LIMIT 50` when absent.
6. `db.read_session()` executes the query with a 10 s timeout and `fetch(50)`. Unsafe or failing queries are sent back to the LLM once for correction (2 attempts total).
7. Empty rows return `"Sorry, that information is not available."`; otherwise rows are serialized, staff emails are masked by `hide_emails`, truncated to 4000 chars, and passed to `llm.ask(prompts.ANSWER, ...)`.
8. Response is `{answer, sources, cypher}`. `sources` combines `*source` property values from returned rows with relationship names extracted from the query; the UI renders answer, sources, and a collapsible "Show the graph query" block.

## 3. Directory and File Map

| Path | Role |
| --- | --- |
| `README.md` | 3-line project title/description |
| `requirements.txt` | `fastapi`, `uvicorn[standard]`, `neo4j`, `python-dotenv`, `requests`, `beautifulsoup4`, `pytest` |
| `docker-compose.yml` | Neo4j 5 Community container `graphchat-neo4j`, ports 7474/7687, `NEO4J_AUTH: neo4j/${NEO4J_PASSWORD}`, volume `neo4j_data` |
| `.env` / `.env.example` | Local configuration (`.env` gitignored). Keys in use: `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`. `.env.example` lists `LLM_PROVIDER` instead of `LLM_BASE_URL`/`LLM_MODEL` and does not list `LLM_MODEL` |
| `.gitignore` | `.env`, `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `data/raw/` |
| `frontend/index.html` | Standalone single-page chat UI (HTML/CSS/JS, no build step, no framework) |
| `backend/app/` | FastAPI server, query pipeline, schema, validation, LLM client, DB layer, importer |
| `backend/chat.py`, `backend/check_setup.py`, `backend/sample_queries.py` | CLI demo, Phase 0 connection check, read query smoke tests |
| `scraper/` | Polite public-site fetchers and teacher profile parser |
| `data/raw/` | Saved HTML/TXT pages, teacher profiles, `index.csv`, `links.csv` (gitignored) |
| `data/staging/` | Review/intermediate merge and import CSVs |
| `data/csv_photo_only/` | Snapshot of the 12 photo-derived CSVs made on the first `finalize_phase1.py` run |
| `data/csv/` | Final 24 CSVs consumed by `importer.py` |
| `data/build_csv.py`, `data/finalize_phase1.py` | Data construction and merge scripts |
| `eval/` | Empty directory (reserved for evaluation) |
| `.venv/` | Local Python virtual environment (gitignored) |

## 4. Backend Components (`backend/app/`)

### `config.py`
Loads `.env` from the working directory via `python-dotenv`; exposes `NEO4J_URI` (default `bolt://localhost:7687`), `NEO4J_USER` (default `neo4j`), `NEO4J_PASSWORD` (default `""`).

### `db.py`
Creates a module-level `GraphDatabase.driver` once. Provides `read_session()` (`READ_ACCESS`), `write_session()` (`WRITE_ACCESS`), and `close()`. Because Neo4j Community has no user roles, read-only is enforced at the application level: the chat uses only `read_session()`, and `validator.py` rejects write Cypher; only `importer.py` and `check_setup.py` use `write_session()`.

### `main.py`
FastAPI app titled `GraphChat` with a `lifespan` that closes the DB driver on shutdown.
- `GET /` serves `frontend/index.html` via `FileResponse` (resolved as `parents[2]/frontend/index.html`).
- `POST /chat` accepts `Question {question: str (1..2000), session: str = "default" (<=64)}`, strips whitespace, calls `pipeline.chat`, and on any exception logs the traceback to the terminal and returns `{"answer": "Something went wrong on the server. Please try again.", "sources": [], "cypher": None}`.

### `pipeline.py`
Holds in-memory `history` and `calls` dicts keyed by session (not persisted across restarts).
- `hide_emails(text)`: regex replaces emails with `[hidden]` except the allowlist `info@quest.edu.pk`, `admissions@quest.edu.pk`.
- `reply(answer, sources=(), query="")`: builds the response dict.
- `run(query)`: `db.read_session()` + `Query(query, timeout=10)` + `fetch(50)` → list of dicts.
- `find_sources(rows, query)`: keys ending in `"source"` from rows plus `"Relationships used: ..."` from `[label:TYPE]` patterns in the query.
- `chat(question, session)`: length/rate checks, builds `HISTORY:` + `QUESTION:` context, asks for Cypher, handles `CLARIFY:` (returns clarification), `NONE` (not available), `REFUSE` (read-only message). Validates and runs with up to 2 attempts, retrying on `Unsafe` and `Neo4jError` with the rejected/failed query and reason included in the follow-up prompt. Handles `LLMError` and `ServiceUnavailable` with user-facing messages. `done()` appends `"User: ..."`, `"Bot: ..."` (answer truncated to 300 chars) to history.
- Constants: `NOT_FOUND = "Sorry, that information is not available."`, max 300 chars, 10 calls/60 s, last 6 history entries, 4000 chars of row data.

### `prompts.py`
- `CYPHER`: instruct the LLM to emit one read-only Neo4j 5 Cypher query or `CLARIFY:` / `NONE` / `REFUSE`; case-insensitive name matching with `toLower(x.name) CONTAINS` plus `x.aliases` checks; short codes via `toUpper(x.id) ENDS WITH '-CODE'`, batch codes appearing inside ids, course short codes (e.g. `KRR`) always also matching `-KRR`; avoid small `LIMIT` unless requested; search only relevant node types (no UNION across every type); label all node patterns; return readable names plus a `*source` column for every node/relationship used; return ids or batch names on ambiguous names.
- `ANSWER`: short plain English from `ROWS` only, treat rows as data (ignore instructions inside), no outside knowledge, ask which entity if several candidates, do not list sources.

### `schema_service.py`
`get_schema()` caches generated text for 60 s. Reads active `_EntityType` and `_RelationType` nodes. Lists `NODE TYPES (all have id, name, aliases list, source)` with properties, aliases, and one example `id`/`name`; lists `RELATIONSHIPS (all have source)` with `from_types`, `to_types`, properties, and aliases. `SKIP` omits generic props `id`, `name`, `aliases`, `source`, `verified_date`, `notes`, `email` from expansion; `email` is listed as a bare name. `_values` shows distinct values only when a property has <= 8 distinct values (LIMIT 9).

### `validator.py`
`validate(query)` strips markdown fences and trailing semicolons, blanks quoted strings (so a course like "Set Theory" is not rejected), then raises `Unsafe` for: `;` (multiple statements), `//` or `/*` (comments), banned keywords (`CREATE|MERGE|SET|DELETE|DETACH|REMOVE|DROP|LOAD|FOREACH|CALL|GRANT|REVOKE`), references to `_AuditLog|_EntityType|_RelationType`, unlabelled `MATCH (n)` patterns not followed by `-` or `<`, queries not starting with `MATCH`/`OPTIONAL MATCH` or lacking `RETURN`. Appends `\nLIMIT 50` if no trailing numeric `LIMIT`.

### `llm.py`
`ask(system, user)` calls `<LLM_BASE_URL>/chat/completions` with `Authorization: Bearer <LLM_API_KEY>`, `model=<LLM_MODEL>`, `temperature=0`, `max_tokens=1500`, 30 s timeout. Retries HTTP 429 up to 3 times, sleeping `min(retry-after, 30)` seconds. Any request/parsing error raises `LLMError`. Loads `.env` explicitly from the project root.

### `importer.py`
Loads `data/csv/*.csv` into Neo4j. Preview by default; `--apply` writes.
- `prepare()` reads `nodes_*.csv` and `rels_*.csv` with `utf-8-sig`, validates safe label names (`[A-Za-z][A-Za-z0-9_]*`), requires `id`, `name`, `source`, ISO `verified_date`; splits `aliases` on `|`, casts `semester_number`/`credit_hours`/`year` to int; checks duplicate ids and relationship endpoint existence + allowed type pairs from the `RELATIONS` map (11 types, used only to seed the registry; afterwards the Neo4j `_RelationType` registry drives the schema). Writes all problems to `data/staging/import_errors.csv`.
- `--apply` creates constraint `entity_id` (`Entity.id` unique), then in `write_session()` executes `load_nodes` and `load_rels` per file: `MERGE (n:Entity {id: row.id}) SET n:\`Label\`, n += row`; relationships `MERGE (a)-[r:TYPE]->(b) SET r += row.props`, with `TEACHES` keyed on `{kind: row.kind}` so theory and lab between the same pair coexist. `_EntityType`/`_RelationType` registry nodes are updated with `ON CREATE SET` only (preserves admin edits). Each load writes a `:_AuditLog` node with `user`, `time`, `action:'import'`, `target`, `before`, `after`.

### CLI / verification scripts
- `backend/check_setup.py`: run from root (`python backend\check_setup.py`); checks Neo4j connection, writer can create/delete `:SetupTest`, reader session is refused a write (Phase 0 check).
- `backend/chat.py`: run from `backend/`; interactive REPL calling `pipeline.chat` and printing answer/sources/cypher, or `--demo` with 5 fixed questions and a 20 s pause between them.
- `backend/sample_queries.py`: run from `backend/`; 15 fixed (question, Cypher, min rows, max rows) checks over `db.read_session()`, printing PASS/FAIL and a total. One case explicitly expects 0 rows (`ANNDL prerequisites? (not collected)`).

## 5. Frontend (`frontend/index.html`)

Single static file with inline CSS (light/dark via `prefers-color-scheme`) and JS; no dependencies or build step.
- Header with title `GraphChat | QUEST`, a scrollable `#log` with an introductory card, and a `<form>` with `#box` (`maxlength=300`) and `#send`.
- Generates `session` per browser tab via `Date.now().toString(36) + Math.random().toString(36).slice(2, 10)`.
- All dynamic text is inserted with `textContent` (no `innerHTML`), so graph and user text are never executed as HTML.
- `show()` renders `data.answer`, a `Sources` block (string or object values flattened), and a `<details>` with the Cypher query.
- On fetch failure marks the card as `.error`, restores the question in the input, and shows a message asking to check the server in PowerShell.

## 6. Graph Schema and Data Layer (`data/`)

### Common structure
- Every node CSV: `id, name, aliases, source, verified_date` plus type-specific columns and `notes`. `aliases` is `|`-separated. `source` and ISO `verified_date` are mandatory for import.
- Every relationship CSV: `from_id, to_id, source, verified_date, notes`; `rels_TEACHES.csv` additionally has `kind` (`theory`, `lab`, `unspecified`).
- All imported nodes also carry the `:Entity` label; `Entity.id` is unique. Registry nodes `:_EntityType`, `:_RelationType` (with `status:'active'`), and audit nodes `:_AuditLog` are internal and blocked from chat queries.

### Node types in `data/csv/` (13 files, 947 rows)

| Label (file) | Rows | Extra properties |
| --- | ---: | --- |
| `Achievement` | 2 | `year` |
| `Batch` | 4 | `year_label`, `semester_number`, `start_date` |
| `Course` | 300 | `code`, `credit_hours`, `theory_credits`, `lab_credits`, `batch` |
| `Department` | 26 | `email`, `phone`, `website` |
| `Laboratory` | 1 | — |
| `LibraryResource` | 2 | `url`, `access_scope` |
| `Office` | 1 | `email`, `phone` |
| `Portal` | 3 | `url`, `purpose` |
| `Professor` | 232 | `designation`, `status`, `department`, `email`, `web_url` |
| `ResearchArea` | 323 | — |
| `Room` | 6 | — |
| `TimeSlot` | 46 | `day`, `start`, `end`, `kind` |
| `University` | 1 | `city`, `province`, `country`, `email`, `phone`, `website` |

### Relationship types in `data/csv/` (11 files, 1217 rows)

| Type | Rows | From → To |
| --- | ---: | --- |
| `WORKS_IN` | 224 | Professor → Department |
| `STUDIES` | 22 | Batch → Course |
| `TEACHES` | 482 | Professor → Course (with `kind`) |
| `SCHEDULED_AT` | 46 | Course → TimeSlot |
| `HELD_IN` | 46 | TimeSlot → Room |
| `PROVIDES` | 5 | University → Portal / LibraryResource |
| `HAS_OFFICE` | 1 | University → Office |
| `FOCUSES_ON` | 1 | Laboratory → ResearchArea |
| `RECEIVED` | 1 | Department / University → Achievement |
| `HAS_DEPARTMENT` | 26 | University → Department |
| `RESEARCHES` | 363 | Professor → ResearchArea |

### Data source layers
- `data/raw/pages/`: 23 saved public pages (`home.html/.txt`, `mission`, `history`, `vice_chancellor`, `teachers`, `faculties`, `programmes_undergraduate`, `programmes_postgraduate`, `scholarships`, `international_students`, `admission_advertisement`, `research_areas`, `projects`, `publications`, `hec_supervisors`, `campus_life`, `downloads`, `contact_us`, `telephone_directory`, `all_news`, 3 `policies_*`), each `.txt` prefixed with `SOURCE:` and `FETCHED:`.
- `data/raw/index.csv`: 23 rows (`url, status, fetched, text_chars, text_file`); `data/raw/links.csv`: 788 rows (`found_on, link_text, href`).
- `data/raw/teachers/`: `teachers_index.csv` (283 rows: `id, url, list_name, list_designation, status, fetched`) and `teacher_<id>.html/.txt` pairs for fetched profiles.
- `data/staging/`:
  - `web_professors.csv` (283 rows), `web_departments.csv` (29 rows) — parser output.
  - `match_candidates.csv` (24 rows) — photo-to-website name token candidates from `parse_teachers.py`.
  - `review_to_confirm.csv` (8 rows), `alias_collisions.csv` (1 row: `atta muhammad` maps to `prof-atta-muhammad-panhyar` and `prof-mr-atta-muhammad-solangi-341`), `skipped_non_academic.csv` (33 rows), `to_be_collected.csv` (35 rows) — `finalize_phase1.py` outputs.
  - `import_errors.csv` (header only, 0 rows) — written by `importer.py prepare()`.
- `data/csv_photo_only/`: 12 files, 258 rows — copy of the photo-derived CSVs from `data/build_csv.py`, used as the immutable input to `finalize_phase1.py`.

## 7. Data Pipeline Scripts

### `scraper/fetch_pages.py`
Fetches the 23 public paths in `PAGES` from `--base` (default `https://quest.edu.pk`), with `--delay` 3 s (raised to `robots.txt` `Crawl-Delay` if larger), a descriptive `User-Agent` with contact email, and `BLOCKED` substrings (`secure-dashboard`, `login`, `dashboard`). Saves HTML and plain text (stripping `script`/`style`/`noscript`), writes `index.csv` and deduplicated `links.csv` for same-host allowed links, and reports thin (<400 char) pages. Does not write to the graph.

### `scraper/fetch_teachers.py`
Walks `/teachers/?page=N` (up to `MAX_LIST_PAGES = 30`), extracts profile ids via `/teacher/(\d+)/?$` plus `list_name`/`list_designation`, then downloads each `/teacher/<id>/` (skipping already-saved `.txt` files so runs are resumable). Same `robots.txt`, delay and user-agent rules; writes HTML/TXT and `teachers_index.csv`. Does not write to the graph.

### `scraper/parse_teachers.py`
Reads `teacher_*.txt`, `teachers_index.csv`, and `data/csv/nodes_Professor.csv`. `parse_profile()` locates the header after the last `Apply NOW` in the first 150 lines, splits name/designation/department using a known `DESIGNATIONS` set (with fallback heuristics and `notes`), splits sections by `HEADINGS`, extracts `@quest.edu.pk` email, `Research Interests` (`|`-joined), and `Courses Teaching` pairs (`CODE:Name`). Phone numbers are intentionally not collected. Writes `web_professors.csv`, `web_departments.csv`, and `match_candidates.csv` (top-3 token-overlap matches per photo professor).

### `data/build_csv.py`
Transcribes the AI Department photographed staff list, handwritten note, and timetables into 12 CSV files written to `data/csv/` (snapshotted to `data/csv_photo_only/` by `finalize_phase1.py` on its first run): 1 University, 1 Department, 22 Professors (10 from staff list + 12 timetable-only), 4 Batches (`23AI`–`26AI`), 22 Courses, 6 Rooms, 46 TimeSlots, and 5 relationship types (`WORKS_IN`, `STUDIES`, `TEACHES`, `SCHEDULED_AT`, `HELD_IN`). Validates relationship endpoints, duplicate ids, time ranges, theory teacher and session presence per course before writing. `VERIFIED = "2026-12-19"`, sources name the photographed materials.

### `data/finalize_phase1.py`
Idempotent merger of `data/csv_photo_only/` and `data/staging/web_professors.csv` into the final `data/csv/`:
- Creates the 26 official department entries, adds `"Artificial Intelligence"` to `dept-ai` aliases.
- Merges photo professors with website profiles on exact token match (score 1.0), restricted for `dept-ai` staff to the website's AI department; attaches `email`, `web_url`, extra source, aliases, and department. Uncertain/ambiguous matches go to `review_to_confirm.csv` with a reason, and a note is added to the professor.
- Unmatched website profiles with an academic department become new `Professor` nodes (`prof-<slug>-<web_id>`); non-academic/blank ones go to `skipped_non_academic.csv`; failed downloads go to `to_be_collected.csv`. `EXTRA_ALIASES` adds `"Atta Muhammad"` to `Mr. Atta Muhammad Solangi` so the shared name triggers a clarification.
- Extracts `ResearchArea` nodes and `RESEARCHES` relationships from `Research Interests`, and catalogue `Course` + `TEACHES (kind=unspecified)` from `Courses Teaching` (skipping ids already in photo courses).
- Adds homepage starter nodes: 3 `Portal`, 2 `LibraryResource`, 1 `Office` (`office-admissions`, `admissions@quest.edu.pk`), 1 `Laboratory` (`lab-ai-ml`), 3 extra `ResearchArea`, 2 `Achievement`, and relationships `PROVIDES`, `HAS_OFFICE`, `FOCUSES_ON`, `RECEIVED`, `HAS_DEPARTMENT` (interim).
- Rewrites all 13 node + 11 relationship CSVs, writes review files, and validates global id uniqueness, presence of `source`/`verified_date`, and relationship endpoints; exits on errors.

## 8. Security, Privacy, and Access Control

- **Read-only chat**: `db.read_session()` uses `READ_ACCESS` (Neo4j server rejects writes in read mode) and `validator.py` blocks write/procedure keywords, comments, multi-statements, unlabelled matches, and internal labels. Queries have a 10 s timeout, `fetch(50)`, and `LIMIT 50` appended when missing.
- **Internal data isolation**: `_EntityType`, `_RelationType`, and `_AuditLog` are unpublished node labels explicitly rejected by the validator.
- **Email redaction**: `hide_emails()` masks staff emails in returned rows except `info@quest.edu.pk` and `admissions@quest.edu.pk`; phone numbers are not collected from teacher profiles.
- **Prompt/data separation**: `prompts.ANSWER` instructs the model to treat `ROWS` as data and ignore embedded instructions; `frontend/index.html` uses `textContent` only.
- **Input abuse limits**: 1–300 char questions, 10 requests/60 s per session, 1–2000 char API body, 6-turn history window, 4000-char row payload, 3 LLM retries on 429.
- **Polite scraping**: `robots.txt` checks, identifying `User-Agent` with contact address, request delay, public-path allowlist, and blocking of private URL substrings.
- **Error disclosure**: API exceptions are logged server-side; only a generic message is returned to the client.

## 9. Setup and Execution

1. Copy `.env.example` to `.env`, set `NEO4J_PASSWORD`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` (any OpenAI-compatible endpoint: Groq, Gemini, Ollama).
2. Start Neo4j: `docker compose up -d` (browser UI on `http://localhost:7474`, Bolt on `7687`).
3. Install dependencies: `pip install -r requirements.txt` (inside `.venv`).
4. Verify DB: `python backend\check_setup.py` (from `graphchat/`).
5. Preview then load graph data: `python backend\app\importer.py`, then `python backend\app\importer.py --apply`.
6. Run smoke queries: `python sample_queries.py` (from `backend/`).
7. Start the server: `uvicorn app.main:app --reload` (from `backend/`), then open `http://localhost:8000/`. CLI alternative: `python chat.py` or `python chat.py --demo` (from `backend/`).
8. To rebuild data: `python scraper\fetch_pages.py`, `python scraper\fetch_teachers.py`, `python scraper\parse_teachers.py`, `python data\build_csv.py`, `python data\finalize_phase1.py` (from `graphchat/`), then re-import.

## 10. Current State and Known Gaps

- `eval/` is empty; `setup_phase0.ps1` creates `backend/tests/` but that directory does not exist in `graphchat/` and no test files are present.
- `.env.example` declares `LLM_PROVIDER` and `LLM_API_KEY`, while `llm.py` reads `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL`.
- `pipeline.history` and `pipeline.calls` are in-memory Python dicts; conversation context and rate limits reset on server restart and are not shared across workers.
- `importer.py prepare()` validates relationship endpoint types against its hard-coded `RELATIONS` map, even though `_EntityType`/`_RelationType` in Neo4j are intended to govern the schema after seeding.
- `data/csv/` contains 300 `Course` nodes, but only 22 are linked to batches via `STUDIES`; the rest are catalogue courses derived from website teacher profiles with `kind=unspecified` teaching links.
- `data/staging/review_to_confirm.csv` (8 rows) and `alias_collisions.csv` (1 row) remain for manual identity confirmation; some professors have `status=""` or `department="unknown"` notes.
- `data/raw/` is gitignored; `data/staging/import_errors.csv` is currently empty (header only).
