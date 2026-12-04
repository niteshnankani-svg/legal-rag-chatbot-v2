from pathlib import Path

import pytest

from legal_rag.ingestion.pipeline import load_act
from legal_rag.ingestion.stitch import build_vocabulary, stitch_act
from legal_rag.ingestion.tree import build_tree

FILES = {
    "BNS": Path("data/raw/bns_2023.pdf"),
    "BSA": Path("data/raw/bsa_2023.pdf"),
}


def sections_of(act: str):
    if not FILES[act].exists():
        pytest.skip("Act PDFs are not stored in git")
    elements, _rows = load_act(FILES[act], act)
    return {s.number: s for s in build_tree(
        stitch_act(act, elements, build_vocabulary([e.text for e in elements])))}


def test_bns_paths():
    sections = sections_of("BNS")
    assert len({s.chapter_number for s in sections.values()}) == 20
    assert sections["351"].path == "BNS > Chapter XIX > Section 351"
    assert sections["356"].path == "BNS > Chapter XIX > Of defamation > Section 356"
    assert sections["351"].chapter_title.startswith("OF CRIMINAL INTIMIDATION")


def test_bsa_parts_and_long_subheading():
    sections = sections_of("BSA")
    assert sorted({s.part for s in sections.values()}) == [
        "PART I", "PART II", "PART III", "PART IV"]
    assert sections["26"].subheading == "Statements by persons who cannot be called as witnesses"
