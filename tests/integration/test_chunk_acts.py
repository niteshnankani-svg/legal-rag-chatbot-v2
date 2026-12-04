from collections import Counter
from pathlib import Path

import pytest

from legal_rag.ingestion.chunk import MAX_WORDS, chunk_rows, chunk_sections, words
from legal_rag.ingestion.pipeline import load_act
from legal_rag.ingestion.stitch import build_vocabulary, stitch_act, stitch_rows
from legal_rag.ingestion.tree import build_tree


def test_bns_every_section_chunked_within_limit_nothing_lost():
    path = Path("data/raw/bns_2023.pdf")
    if not path.exists():
        pytest.skip("Act PDFs are not stored in git")
    elements, _rows = load_act(path, "BNS")
    sections = build_tree(stitch_act(
        "BNS", elements, build_vocabulary([e.text for e in elements])))
    chunks = chunk_sections(sections)
    assert {c.section_id for c in chunks} == {
        f"BNS-{s.number}" for s in sections}
    assert len({c.id for c in chunks}) == len(
        chunks)                 # ids unique
    assert all(words(c.text) <= MAX_WORDS for c in chunks)
    for s in sections:                                                 # no word lost
        mine = Counter(w for c in chunks if c.section_id == f"BNS-{s.number}"
                       for w in c.text.split() if w != "…")
        assert not Counter(s.text.split()) - mine, s.number
    piece = next(c for c in chunks if c.id ==
                 "BNS-196-2")             # metadata
    assert (piece.chapter_number, piece.section_number,
            piece.subsections) == ("XI", "196", ["(1)", "(2)"])


def test_bnss_table_rows_become_chunks_linked_to_bns():
    path = Path("data/raw/bnss_2023.pdf")
    if not path.exists():
        pytest.skip("Act PDFs are not stored in git")
    elements, rows = load_act(path, "BNSS")
    chunks = chunk_rows(stitch_rows(
        rows, build_vocabulary([e.text for e in elements])))
    assert Counter(c.schedule for c in chunks) == {
        "FIRST": 466, "FIRST-II": 3, "359(1)": 37, "359(2)": 13}
    # condition rows completed
    assert sum(" … " in c.text for c in chunks) == 21
    assert all(c.refers_to for c in chunks if c.schedule != "FIRST-II")
