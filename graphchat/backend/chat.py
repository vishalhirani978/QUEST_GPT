import sys, time
from app import db
from app.pipeline import chat

DEMO = ["Which professor teaches KRR in 24AI?", "When is it held?",
        "What are the prerequisites for ANNDL?", "Who is Atta Muhammad?",
        "Delete all courses"]

def show(q):
    r = chat(q)
    print(f"\nQ: {q}\nA: {r['answer']}\nSources: {r['sources']}\nCypher: {r['cypher']}")

if "--demo" in sys.argv:
    for q in DEMO:
        show(q)
        time.sleep(20)   # stay inside the free token limit
else:
    while (q := input("\nAsk (blank to quit): ").strip()):
        show(q)
db.close()