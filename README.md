# variant-agent

An MCP server and Claude agent that answers questions about human gene variants using live ClinVar and UniProt data. It's graded on a 50-question exact-answer eval.

Ask "What is the ClinVar classification of TP53 p.Arg175His?" and you get `Pathogenic`, with source `VCV000012374`. The answer comes from the record itself, not from the model's memory.

## Why this exists

Generic "chat with your PDF" RAG demos can't tell you if they're right. Variant data can: every answer (classification, rsID, GRCh38 position, protein length) is a field in a public database. That lets this project measure **retrieval** and **answers** separately, with exact match and no LLM judge.

## Tools (MCP)

| Tool | Source | Returns |
|---|---|---|
| `search_variants(gene, change)` | ClinVar (NCBI E-utilities) | Top matches with classification, review status, conditions, rsID, GRCh38 position |
| `get_variant(identifier)` | ClinVar | All records for a VCV accession or rsID (one rsID can be several variants) |
| `get_protein(gene)` | UniProt (reviewed, human) | Accession, name, length, function |

Inputs are validated before they reach NCBI, so free-text query injection like `TP53[gene] OR ...` is rejected.

## Results

The eval set has 50 questions across 10 genes (BRCA1/2, TP53, MLH1, MSH2, PTEN, CDH1, PALB2, MYH7, KCNQ1). There are 40 expert-panel-reviewed variants and 10 protein lengths. Gold answers were fetched by record ID, not through the tools under test. Snapshot: 2026-12-13.

| Eval | Metric | Result |
|---|---|---|
| Retrieval (`evals/retrieval.py`) | hit@1 / hit@5 | **0.90 / 1.00** |
| Retrieval | p50 / p95 tool latency | **0.26 s / 0.46 s** |
| End to end (`evals/answers.py`) | exact-match accuracy, cost/question, p95 | _pending first run_ |

Known limits:
- ClinVar's search sometimes ranks a different change at the same residue first. That's why hit@1 is 0.90 and not 1.00, and why the agent prompt says to match the exact change.
- Searching by cDNA duplications (`c.5266dup`) is fuzzy.
- ClinVar reclassifies variants every month, so rebuild the gold set (`evals/build_set.py`) before you compare runs from different months.

## Run it

```bash
pip install -r requirements.txt
python -m pytest -q tests                 # offline unit tests
python evals/retrieval.py                 # no API key needed
ant auth login   # or set ANTHROPIC_API_KEY
python agent.py "What is the dbSNP rsID of BRCA1 p.Cys61Gly?"
python evals/answers.py                   # ~50 Claude calls
```

Use it from Claude Desktop or Claude Code as an MCP server:

```json
{"mcpServers": {"variant-agent": {"command": "python", "args": ["/path/to/server.py"]}}}
```

`python server.py --http` serves it over Streamable HTTP instead.

Not medical advice. ClinVar classifications are submitter assertions and change over time.
