"""MCP server: look up human gene variants (ClinVar) and proteins (UniProt)."""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from mcp.server.mcpserver import MCPServer

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
UNIPROT = "https://rest.uniprot.org/uniprotkb"
GENE_RE = re.compile(r"^[A-Za-z0-9-]{1,20}$")

mcp = MCPServer("variant-agent", instructions="Answer only from tool results; say 'not found' rather than guess.")


def _get(url: str, tries: int = 3) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "variant-agent/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code != 429 or tries <= 1:  # NCBI allows 3 requests/s without an API key
            raise
        time.sleep(1)
        return _get(url, tries - 1)


def _summarize(rec: dict) -> dict:
    g = rec.get("germline_classification") or {}
    vs = (rec.get("variation_set") or [{}])[0]
    loc = next((l for l in vs.get("variation_loc", []) if l.get("assembly_name") == "GRCh38"), {})
    rsid = next((x["db_id"] for x in vs.get("variation_xrefs", []) if x["db_source"] == "dbSNP"), None)
    return {
        "accession": rec.get("accession"),
        "name": rec.get("title"),
        "gene": ", ".join(x["symbol"] for x in rec.get("genes", [])),
        "type": rec.get("obj_type"),
        "protein_change": ", ".join((rec.get("protein_change") or "").split(", ")[:5]),
        "classification": g.get("description"),
        "review_status": g.get("review_status"),
        "last_evaluated": (g.get("last_evaluated") or "")[:10],
        "conditions": [t["trait_name"] for t in g.get("trait_set", [])][:5],
        "rsid": f"rs{rsid}" if rsid else None,
        "grch38": f"chr{loc['chr']}:{loc['start']}" if loc else None,
    }


def clinvar(term: str, limit: int = 5) -> list[dict]:
    q = urllib.parse.urlencode({"db": "clinvar", "term": term, "retmax": limit, "retmode": "json"})
    ids = _get(f"{EUTILS}/esearch.fcgi?{q}")["esearchresult"]["idlist"]
    if not ids:
        return []
    res = _get(f"{EUTILS}/esummary.fcgi?db=clinvar&retmode=json&id={','.join(ids)}")["result"]
    return [_summarize(res[i]) for i in res["uids"]]


@mcp.tool()
def search_variants(gene: str, change: str = "", limit: int = 5) -> list[dict]:
    """Search ClinVar variants in a gene. Optional change is HGVS, e.g. 'p.Arg175His' or 'c.524G>A'."""
    if not GENE_RE.match(gene):
        raise ValueError("gene must be a gene symbol like BRCA1")
    term = f"{gene}[gene]" + (f' AND "{change.replace(chr(34), "")}"[Variant name]' if change else "")
    return clinvar(term, max(1, min(limit, 20)))


@mcp.tool()
def get_variant(identifier: str) -> list[dict]:
    """Get ClinVar variants by accession (VCV000017661) or dbSNP id (rs80357906). One rsID can match several variants."""
    if not re.fullmatch(r"(VCV\d{9}|rs\d+)", identifier.strip(), re.I):
        raise ValueError("identifier must look like VCV000017661 or rs80357906")
    return clinvar(identifier.strip(), 10)


@mcp.tool()
def get_protein(gene: str) -> dict:
    """Get the reviewed human UniProt entry for a gene: accession, name, length, function."""
    if not GENE_RE.match(gene):
        raise ValueError("gene must be a gene symbol like BRCA1")
    q = urllib.parse.urlencode({
        "query": f"gene_exact:{gene} AND organism_id:9606 AND reviewed:true",
        "fields": "accession,protein_name,length,cc_function", "size": 1, "format": "json"})
    hits = _get(f"{UNIPROT}/search?{q}")["results"]
    if not hits:
        return {"error": "not found"}
    h = hits[0]
    func = next((c["texts"][0]["value"] for c in h.get("comments", []) if c.get("commentType") == "FUNCTION"), "")
    return {
        "accession": h["primaryAccession"],
        "name": h["proteinDescription"]["recommendedName"]["fullName"]["value"],
        "length": h["sequence"]["length"],
        "function": func[:600],
    }


if __name__ == "__main__":
    mcp.run("streamable-http" if "--http" in sys.argv else "stdio")
