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


def test_bnss_section_359_tables_are_rows_not_text():
    path = Path("data/raw/bnss_2023.pdf")
    if not path.exists():
        pytest.skip("Act PDFs are not stored in git")
    elements, rows = load_act(path, "BNSS")
    first = [r for r in rows if r.schedule == "359(1)"]
    second = [r for r in rows if r.schedule == "359(2)"]
    assert (len(first), len(second)) == (37, 13)
    theft = next(r for r in first if r.cells[1] == "303(2)")
    assert theft.cells == [
        "Theft.", "303(2)", "The owner of the property stolen."]
    vocab = build_vocabulary([e.text for e in elements])
    section = next(b for b in stitch_act("BNSS", elements, vocab)
                   if b.kind == BlockKind.SECTION and b.number == "359")
    assert "Enticing" not in section.text            # table rows no longer mixed in
    assert "(9) No offence shall be compounded" in section.text
