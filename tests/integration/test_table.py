from pathlib import Path

import pdfplumber
import pytest

from legal_rag.ingestion.table import parse_table_page

BNSS_PDF = Path("data/raw/bnss_2023.pdf")
DPDP_PDF = Path("data/raw/dpdp_2023_gazette.pdf")


@pytest.mark.skipif(not DPDP_PDF.exists(), reason="Act PDFs are not stored in git")
def test_dpdp_schedule_has_seven_rows():
    with pdfplumber.open(DPDP_PDF) as pdf:
        rows = parse_table_page(pdf.pages[20], "DPDP", 21, "THE")
    assert len(rows) == 7
    assert rows[0].cells[0] == "1."
    assert rows[6].cells[2] == "May extend to fifty crore rupees."


@pytest.mark.skipif(not BNSS_PDF.exists(), reason="Act PDFs are not stored in git")
def test_bnss_page_159_continuation_then_section_57():
    with pdfplumber.open(BNSS_PDF) as pdf:
        rows = parse_table_page(pdf.pages[158], "BNSS", 159, "FIRST")
    assert rows[0].is_continuation
    assert rows[1].cells[0] == "57"
    assert len(rows[1].cells) == 6


@pytest.mark.skipif(not BNSS_PDF.exists(), reason="Act PDFs are not stored in git")
def test_bnss_stray_number_returns_to_punishment():
    with pdfplumber.open(BNSS_PDF) as pdf:
        rows = parse_table_page(pdf.pages[187], "BNSS", 188, "FIRST")
    row = next(r for r in rows if r.cells[0] == "356(2)")
    assert "for 2 years" in row.cells[2]
    assert row.cells[3].startswith("Non-cognizable")


@pytest.mark.skipif(not BNSS_PDF.exists(), reason="Act PDFs are not stored in git")
def test_bnss_versions_of_one_section_are_separate_rows():
    with pdfplumber.open(BNSS_PDF) as pdf:
        rows = parse_table_page(pdf.pages[188], "BNSS", 189, "FIRST")
    main = [r for r in rows if r.schedule == "FIRST"]
    assert [r.cells[0] for r in main] == [
        "356(3)", "356(3)", "356(4)", "356(4)", "357"]
    assert main[0].cells[5] == "Court of Session."
    assert main[1].cells[5] == "Magistrate of the first class."


@pytest.mark.skipif(not BNSS_PDF.exists(), reason="Act PDFs are not stored in git")
def test_bnss_line_ending_word_stays_in_punishment():
    with pdfplumber.open(BNSS_PDF) as pdf:
        rows = parse_table_page(pdf.pages[163], "BNSS", 164, "FIRST")
    assert rows[0].cells[2] == "Imprisonment for life, or as above."
    assert rows[0].cells[3] == "Cognizable."


@pytest.mark.skipif(not BNSS_PDF.exists(), reason="Act PDFs are not stored in git")
def test_bnss_part_two_other_laws():
    with pdfplumber.open(BNSS_PDF) as pdf:
        rows = parse_table_page(pdf.pages[188], "BNSS", 189, "FIRST")
    part_two = [r for r in rows if r.schedule == "FIRST-II"]
    assert len(part_two) == 3
    assert part_two[2].cells == [
        "If punishable with imprisonment for less than 3 years or with fine only.",
        "Non-cognizable.", "Bailable.", "Any Magistrate.",
    ]
