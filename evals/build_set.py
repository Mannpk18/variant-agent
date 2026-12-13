"""Build the eval set from ClinVar/UniProt records fetched by ID (not via the search tools)."""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server as s

GENES = ["BRCA1", "BRCA2", "TP53", "MLH1", "MSH2", "PTEN", "CDH1", "PALB2", "MYH7", "KCNQ1"]
PCHANGE = re.compile(r"\((p\.[A-Za-z]{3}\d+[A-Za-z]{3})\)$")  # missense only: unambiguous to ask about

rows = []
for gene in GENES:
    recs = s.clinvar(f'{gene}[gene] AND "reviewed by expert panel"[Review status] AND "single nucleotide variant"[Type of variation]', 40)
    picked = [r for r in recs if r["name"] and PCHANGE.search(r["name"]) and r["rsid"] and r["gene"] == gene][:4]
    for i, r in enumerate(picked):
        p = PCHANGE.search(r["name"]).group(1)
        field, label = [("classification", "ClinVar germline classification"), ("rsid", "dbSNP rsID"),
                        ("classification", "ClinVar germline classification"), ("grch38", "GRCh38 position (chr:pos)")][i]
        rows.append({"id": f"{gene}-{p}", "kind": "variant", "gene": gene, "change": p, "gold_accession": r["accession"],
                     "question": f"What is the {label} of {gene} {p}?", "answer": r[field]})
    time.sleep(0.4)
    prot = s.get_protein(gene)
    rows.append({"id": f"{gene}-length", "kind": "protein", "gene": gene,
                 "question": f"How many amino acids long is the human {gene} protein (UniProt canonical)?", "answer": str(prot["length"])})

out = Path(__file__).parent / "questions.jsonl"
out.write_text("".join(json.dumps(r) + "\n" for r in rows))
print(len(rows), "questions ->", out)
