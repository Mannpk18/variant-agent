"""Retrieval eval: do the tools return the gold record? No LLM involved."""
import json, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server as s

qs = [json.loads(l) for l in open(Path(__file__).parent / "questions.jsonl")]
hit1 = hit5 = 0
lat, misses = [], []
for q in qs:
    t = time.perf_counter()
    if q["kind"] == "variant":
        accs = [r["accession"] for r in s.search_variants(q["gene"], q["change"], 5)]
        ok1, ok5 = accs[:1] == [q["gold_accession"]], q["gold_accession"] in accs
    else:
        ok1 = ok5 = str(s.get_protein(q["gene"]).get("length")) == q["answer"]
    lat.append(time.perf_counter() - t)
    hit1 += ok1; hit5 += ok5
    if not ok5: misses.append(q["id"])
    time.sleep(0.35)  # stay under NCBI's 3 req/s

n = len(qs)
lat.sort()
result = {"n": n, "hit@1": round(hit1 / n, 3), "hit@5": round(hit5 / n, 3),
          "p50_s": round(statistics.median(lat), 2), "p95_s": round(lat[int(0.95 * (n - 1))], 2), "misses": misses}
print(json.dumps(result, indent=1))
(Path(__file__).parent / "results_retrieval.json").write_text(json.dumps(result, indent=1))
