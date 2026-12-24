import json, re, time
from neo4j import Query
from neo4j.exceptions import Neo4jError, ServiceUnavailable
from app import db, llm, prompts
from app.schema_service import get_schema
from app.validator import validate, Unsafe

PUBLIC = {"info@quest.edu.pk", "admissions@quest.edu.pk"}
NOT_FOUND = "Sorry, that information is not available."
history, calls = {}, {}

def hide_emails(text):
    """Staff emails stay hidden until QUEST permits showing them."""
    return re.sub(r"[\w.+-]+@[\w.-]+\w",
                  lambda m: m[0] if m[0].lower() in PUBLIC else "[hidden]", text)

def reply(answer, sources=(), query=""):
    return {"answer": answer, "sources": list(sources), "cypher": query}

def run(query):
    with db.read_session() as s:
        result = s.run(Query(query, timeout=10))
        return [r.data() for r in result.fetch(50)]

def find_sources(rows, query):
    found = set()
    for row in rows:
        for key, value in row.items():
            if key.lower().endswith("source"):
                items = value if isinstance(value, list) else [value]
                found.update(str(i) for i in items if i)
    used = sorted(set(re.findall(r"\[\w*:(\w+)", query)))
    return sorted(found) + (["Relationships used: " + ", ".join(used)] if used else [])

def chat(question, session="default"):
    question = question.strip()
    if not question or len(question) > 300:
        return reply("Please ask a question of 1 to 300 characters.")
    recent = [t for t in calls.get(session, []) if time.time() - t < 60]
    if len(recent) >= 10:
        return reply("Too many questions. Please wait a minute.")
    calls[session] = recent + [time.time()]
    past = history.setdefault(session, [])
    context = f"HISTORY:\n{chr(10).join(past[-6:])}\nQUESTION: {question}"
    try:
        prompt = f"{prompts.CYPHER}\nSCHEMA:\n{get_schema()}"
        query = llm.ask(prompt, context)
        for attempt in (1, 2):
            if query.upper().startswith("CLARIFY:"):
                return done(past, question, reply(query[8:].strip()))
            if query.upper().startswith("NONE"):
                return done(past, question, reply(NOT_FOUND))
            if query.upper().startswith("REFUSE"):
                return reply("I can only read information, not change it.")
            try:
                query = validate(query)
                rows = run(query)
                break
            except Unsafe as e:
                if attempt == 2:
                    return reply(f"I can't run that request ({e}).", query=query)
                query = llm.ask(prompt, f"{context}\nRejected query:\n{query}\nReason: {e}. Write a valid one.")
            except Neo4jError as e:
                if attempt == 2:
                    return reply("I couldn't build a working query. Please rephrase.")
                query = llm.ask(prompt, f"{context}\nFailed query:\n{query}\nError: {e.message}")
        if not rows:
            return done(past, question, reply(NOT_FOUND, query=query))
        data = hide_emails(json.dumps(rows, default=str))[:4000]
        answer = llm.ask(prompts.ANSWER, f"{context}\nROWS: {data}")
        return done(past, question, reply(answer, find_sources(rows, query), query))
    except llm.LLMError:
        return reply("The language model is unavailable. Please try again shortly.")
    except ServiceUnavailable:
        return reply("The database is unavailable. Is Docker running?")

def done(past, question, result):
    past += [f"User: {question}", f"Bot: {result['answer'][:300]}"]
    return result