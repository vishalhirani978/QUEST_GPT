"""Run the benchmark and report accuracy and speed."""
import csv
import json
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
from app import db, pipeline

PAUSE = 20   # seconds between questions, for the free LLM limit

questions = []
for name in ("benchmark.json", "benchmark_hard.json"):
    questions += json.loads((HERE / name).read_text(encoding="utf-8"))

rows, times = [], []
for i, item in enumerate(questions, 1):
    start = time.time()
    reply = pipeline.chat(item["q"], session=item.get("s", f"eval{i}"))
    took = time.time() - start
    answer = reply["answer"]
    if item["expect"]:
        ok = all(w.lower() in answer.lower() for w in item["expect"])
    else:
        ok = not reply["sources"] and any(
            x in answer.lower() for x in ("not available", "only read"))
    times.append(took)
    rows.append([item["q"], "PASS" if ok else "FAIL", round(took, 1), answer])
    print(f"{i:2} {'PASS' if ok else 'FAIL'} {took:5.1f}s  {item['q']}")
    time.sleep(PAUSE)

with open(HERE / "results.csv", "w", encoding="utf-8-sig", newline="") as f:
    csv.writer(f).writerows([["question", "result", "seconds", "answer"], *rows])

passed = sum(r[1] == "PASS" for r in rows)
print(f"\nAccuracy: {passed}/{len(rows)} = {100 * passed / len(rows):.0f}%")
print(f"Median time: {statistics.median(times):.1f}s")
db.close()