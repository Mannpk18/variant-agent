"""End-to-end eval: Claude + tools, exact-match scoring. Needs `ant auth login` or ANTHROPIC_API_KEY."""
import json, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import anthropic
import agent

client = anthropic.Anthropic()
qs = [json.loads(l) for l in open(Path(__file__).parent / "questions.jsonl")]
rows = []
for q in qs:
    t = time.perf_counter()
    r = agent.ask(q["question"], client)
    r["latency_s"] = time.perf_counter() - t
    r["correct"] = r["answer"].strip().lower() == q["answer"].lower()
    r["id"] = q["id"]
    rows.append(r)
    print(("PASS" if r["correct"] else "FAIL"), q["id"], "->", r["answer"], "| gold:", q["answer"], flush=True)

lat = sorted(r["latency_s"] for r in rows)
n = len(rows)
summary = {"model": agent.MODEL, "n": n, "accuracy": round(sum(r["correct"] for r in rows) / n, 3),
           "p50_s": round(statistics.median(lat), 1), "p95_s": round(lat[int(0.95 * (n - 1))], 1),
           "cost_per_q_usd": round(sum(r["cost_usd"] for r in rows) / n, 4),
           "avg_tool_calls": round(sum(r["tool_calls"] for r in rows) / n, 2),
           "failures": [r["id"] for r in rows if not r["correct"]]}
print(json.dumps(summary, indent=1))
(Path(__file__).parent / "results_answers.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1))
