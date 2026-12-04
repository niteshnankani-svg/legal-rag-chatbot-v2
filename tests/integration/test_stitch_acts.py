from pathlib import Path

import pytest

from legal_rag.ingestion.parse_models import BlockKind
from legal_rag.ingestion.pipeline import load_act
from legal_rag.ingestion.stitch import build_vocabulary, stitch_act, stitch_rows

ACTS = {
    "BNS": (Path("data/raw/bns_2023.pdf"), 358),
    "BSA": (Path("data/raw/bsa_2023.pdf"), 170),
    "DPDP": (Path("data/raw/dpdp_2023_gazette.pdf"), 44),
}


@pytest.mark.parametrize("act", list(ACTS))
def test_every_section_present_once_with_a_title(act):
    path, last = ACTS[act]
    if not path.exists():
        pytest.skip("Act PDFs are not stored in git")
    elements, _rows = load_act(path, act)
    vocab = build_vocabulary([e.text for e in elements])
    sections = [b for b in stitch_act(
        act, elements, vocab) if b.kind == BlockKind.SECTION]
    numbers = [int("".join(ch for ch in b.number if ch.isdigit()))
               for b in sections]
    assert sorted(set(numbers)) == list(range(1, last + 1))
    assert len(numbers) == len(
        {b.number for b in sections})     # no duplicates
    # every section titled
    assert all(b.title for b in sections)


def test_bnss_table_rows_all_have_a_section():
    path = Path("data/raw/bnss_2023.pdf")
    if not path.exists():
        pytest.skip("Act PDFs are not stored in git")
    elements, rows = load_act(path, "BNSS")
    vocab = build_vocabulary(
        [e.text for e in elements] + [c for r in rows for c in r.cells])
    main = [r for r in stitch_rows(rows, vocab) if r.schedule == "FIRST"]
    assert len(main) == 466
    assert all(r.cells[0] for r in main)
    assert not any("imprison- ment" in c for r in main for c in r.cells)
