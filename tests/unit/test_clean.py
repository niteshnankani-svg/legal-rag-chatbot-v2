import pytest

from legal_rag.ingestion.clean import (
    clean_element,
    clean_row,
    clean_section_number,
    clean_text,
)
from legal_rag.ingestion.parse_models import Element, ElementKind, TableRow


def test_curly_quotes_become_straight():
    assert clean_text("\u201ccognizable\u201d") == '"cognizable"'
    assert clean_text("Government\u2019s") == "Government's"


def test_dashes_are_kept():
    assert clean_text("as follows:\u2014") == "as follows:\u2014"


@pytest.mark.parametrize("raw, expected", [
    ("58 (a)", "58(a)"),
    ("58(b)", "58(b)"),          # already right: unchanged
    ("109(1)", "109(1)"),
    ("1.", "1."),                # DPDP serial number: unchanged
    ("If punishable with death", "If punishable with death"),  # Part II text
])
def test_section_number_spacing(raw, expected):
    assert clean_section_number(raw) == expected


def test_clean_element_returns_new_copy():
    element = Element(act="BNS", page_num=2, kind=ElementKind.LAW_LINE,
                      text="\u201cact\u201d", top=100.0, x0=120.0)
    cleaned = clean_element(element)
    assert cleaned.text == '"act"'
    assert element.text == "\u201cact\u201d"     # original untouched


def test_clean_row_fixes_section_and_quotes():
    row = TableRow(act="BNSS", page_num=159, schedule="FIRST",
                   cells=["58 (a)", "\u201cdesign\u201d", "x", "y", "z", "w"])
    cleaned = clean_row(row)
    assert cleaned.cells[0] == "58(a)"
    assert cleaned.cells[1] == '"design"'
