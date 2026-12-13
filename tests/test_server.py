import pytest
import server

REC = {"accession": "VCV000012374", "title": "NM_000546.6(TP53):c.524G>A (p.Arg175His)", "obj_type": "single nucleotide variant",
       "genes": [{"symbol": "TP53"}], "protein_change": "R175H, R136H",
       "germline_classification": {"description": "Pathogenic", "review_status": "reviewed by expert panel",
                                   "last_evaluated": "2024/09/06 00:00", "trait_set": [{"trait_name": "Li-Fraumeni syndrome"}]},
       "variation_set": [{"variation_xrefs": [{"db_source": "dbSNP", "db_id": "28934578"}],
                          "variation_loc": [{"assembly_name": "GRCh37", "chr": "17", "start": "1"},
                                            {"assembly_name": "GRCh38", "chr": "17", "start": "7675088"}]}]}


def test_summarize_picks_grch38_and_rsid():
    s = server._summarize(REC)
    assert (s["classification"], s["rsid"], s["grch38"], s["last_evaluated"]) == ("Pathogenic", "rs28934578", "chr17:7675088", "2024/09/06")


def test_summarize_handles_sparse_record():
    assert server._summarize({"accession": "VCV1"})["rsid"] is None


@pytest.mark.parametrize("bad", ["TP53[gene] OR 1", "a" * 30, ""])
def test_rejects_query_injection(bad):
    with pytest.raises(ValueError):
        server.search_variants(bad)
