# GraphChat

A chatbot for QUEST Nawabshah that answers only from a Neo4j Knowledge Graph.
The LLM writes the graph query and phrases the answer. The graph supplies the facts.

## Features
- Chat page with sources under each answer
- Read-only chatbot with a query validator
- Admin console: add, rename and retire types; add, edit and delete facts
- Audit log of changes
- New types can be queried without code changes

## How it works
Question -> read schema -> LLM writes Cypher -> validator -> Neo4j (read session)
-> LLM answers from the returned rows -> answer and sources

## Requirements
Windows, Python 3.12, Docker Desktop, and an OpenAI-compatible LLM API key
(tested with Groq, openai/gpt-oss-120b).

## Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install fastapi "uvicorn[standard]" neo4j python-dotenv requests beautifulsoup4 pytest
docker compose up -d
```
Create a `.env` file with: NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, LLM_BASE_URL,
LLM_API_KEY, LLM_MODEL, ADMIN_USER, ADMIN_PASSWORD. Never share this file.

Load the data (the first command is a preview):
```powershell
python backend\app\importer.py
python backend\app\importer.py --apply
```

## Run
```powershell
python -m uvicorn app.main:app --app-dir backend --reload
```
- Chat: http://127.0.0.1:8000
- Admin: http://127.0.0.1:8000/admin

## Test
```powershell
python -m pytest backend\tests -v
python eval\run_eval.py
```
The security tests need the app running.

## Results
- 27 of 27 automated tests passed
- Benchmark: 31 of 32 by automatic check; 32 of 32 after reviewing the one failure
- Median response time: 1.5 s

## Limitations
- Neo4j Community has no user roles, so read-only access relies on read sessions
  and the validator
- No CSV import screen; approval workflow and graph view not built
- Properties have no data types or required/optional setting
- Not tested: record editing, instructions hidden in a record, a library-domain
  graph, first-try query validity, hallucination rate
- Benchmark questions were written from data known to be in the graph
- Permission to use the website data is still to be confirmed