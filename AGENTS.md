# GraphChat

App lives in `graphchat/`, not the repo root. Root `setup_phase0.ps1` regenerates `graphchat/` and overwrites tracked files — do not run it here.

## Commands (run from `graphchat/`, venv `.venv/Scripts/python.exe`)
- Install: `pip install -r requirements.txt`
- Start Neo4j: `docker compose up -d` (required for chat, importer, eval, security tests)
- `.env` must define `NEO4J_PASSWORD`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `ADMIN_USER`, `ADMIN_PASSWORD`. `.env.example` is stale (lists `LLM_PROVIDER`, omits the last four keys).
- Server: `python -m uvicorn app.main:app --app-dir backend --reload` → `http://127.0.0.1:8000`
- Tests: `python -m pytest backend\tests -v` — start server first; `test_security.py` auto-skips when `127.0.0.1:8000` is down. `test_validator.py` runs standalone.
- Data import: `python backend\app\importer.py` (preview), then `--apply`.
- Eval: `python eval\run_eval.py` — 20 s sleep per question (LLM rate limit), writes `eval/results.csv`.

## Architecture
- FastAPI `backend/app/main.py` serves `frontend/{index,admin,facts}.html` via `FileResponse` (`parents[2]/frontend/...`); no static mount, no build step, no npm/framework. Keep frontend self-contained inline HTML/CSS/JS unless adding backend static routes.
- `POST /chat` `{question, session}` → `{answer, sources, cypher}` (300-char max, 10 req/60 s). Pipeline: `prompts.py` → `validator.py` → `db.read_session()` (READ_ACCESS) → `hide_emails()` → `llm.py`.
- Admin `/admin/*` requires `ADMIN_USER`/`ADMIN_PASSWORD` login → Bearer token (2 h, in-memory); frontend stores token in `sessionStorage`.
- `pipeline.history`, `pipeline.calls`, `admin_auth._tokens` are in-memory: lost on restart, single-worker only.

## Invariants (do not break)
- Frontend dynamic text: `textContent` only, never `innerHTML` (prompt-injection defense, `DOCUMENTATION.md:207`).
- Chat DB access is read-only: `read_session()` + `validator.validate()`; `_EntityType`, `_RelationType`, `_AuditLog` are blocked internal labels. Staff emails masked except `info@quest.edu.pk` and `admissions@quest.edu.pk`.
- `data/csv/` is the final generated dataset consumed by `importer.py`; `data/csv_photo_only/` is the immutable input to `finalize_phase1.py`; `data/raw/` is gitignored.

## Docs vs code
`DOCUMENTATION.md` §10 is stale: says `backend/tests/` and `eval/` are empty, but both contain tests/benchmarks/runner. Trust code over that section.

## UI direction (current work)
- Restyle `frontend/index.html`, `admin.html`, `facts.html` in Mistral Chat / DeepSeek style: white base with blue icons/buttons, zero emojis — inline Lucide-style SVG icons (`1.75px` stroke) only.
- Tokens at `:root`: light `#FFFFFF`, `#F7F9FC`, `#0F172A`, `#64748B`, `#2563EB`, `#E2E8F0`; dark via `prefers-color-scheme` + toggle. Fonts: Plus Jakarta Sans / DM Sans / JetBrains Mono.
- Sidebar reflects actual project features (single conversation per tab, links to `/admin`, `/admin/facts`); no invented multi-chat history. Keep `textContent`-only safety.
