from pathlib import Path

import pytest

from legal_rag.ingestion.enrich import enrich
from legal_rag.ingestion.pipeline import load_act
from legal_rag.ingestion.stitch import build_vocabulary, stitch_act
from legal_rag.ingestion.tree import build_tree

FILES = {"BNS": Path("data/raw/bns_2023.pdf"),
         "BNSS": Path("data/raw/bnss_2023.pdf")}


@pytest.fixture(scope="module")
def sections():
    if not all(p.exists() for p in FILES.values()):
        pytest.skip("Act PDFs are not stored in git")
    out = []
    for act, path in FILES.items():
        elements, _rows = load_act(path, act)
        out += build_tree(stitch_act(act, elements,
                          build_vocabulary([e.text for e in elements])))
    return {f"{s.act}-{s.number}": s for s in enrich(out)}


def test_every_link_points_to_a_real_section(sections):
    assert all(ref in sections for s in sections.values()
               for ref in s.cross_refs)


def test_bnss_points_into_bns_where_the_text_says_so(sections):
    # "section 122 of the said Sanhita"
    assert "BNS-122" in sections["BNSS-234"].cross_refs
    # "section 101 thereof" is BNS
    assert "BNSS-101" not in sections["BNSS-234"].cross_refs
    assert {r.split("-")[0] for r in sections["BNSS-33"].cross_refs} == {"BNS"}
