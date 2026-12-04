from collections import Counter
from legal_rag.ingestion.triage import triage
from pathlib import Path

import pytest

from legal_rag.ingestion.scan import scan_pdf
from legal_rag.ingestion.scan_models import PageRole
import pdfplumber

from legal_rag.ingestion.parse import parse_gazette_page
from legal_rag.ingestion.parse_models import ElementKind
from legal_rag.ingestion.text_signals import assign_schedules
from legal_rag.ingestion.parse import parse_first_page, parse_gazette_page
from legal_rag.ingestion.parse_models import ElementKind, ActInfo
from legal_rag.ingestion.parse import parse_first_page, parse_gazette_page, parse_single_column_page
from legal_rag.ingestion.parse import is_enactment
BNS = Path("data/raw/bns_2023.pdf")
DPDP = Path("data/raw/dpdp_2023.pdf")
BNSS = Path("data/raw/bnss_2023.pdf")


@pytest.mark.skipif(not BNSS.exists(), reason="Act PDFs are not stored in git")
def test_bnss_schedules():
    rows = scan_pdf(BNSS, "BNSS")
    schedule = {row.page_num: row.schedule for row in rows}
    assert schedule[157] is None        # last page of the law itself
    assert schedule[158] == "FIRST"     # offences table starts
    assert schedule[189] == "FIRST"     # still the offences table
    assert schedule[190] == "SECOND"    # forms start
    assert schedule[249] == "SECOND"    # last page: still forms


@pytest.mark.skipif(not DPDP.exists(), reason="Act PDFs are not stored in git")
def test_dpdp_page_roles():
    rows = scan_pdf(DPDP, "DPDP")
    roles = [row.role for row in rows]
    assert len(rows) == 25
    # page 4: contents that mention the schedule
    assert roles[3] == PageRole.TOC
    assert roles[4] == PageRole.BODY         # page 5: "BE it enacted"
    assert roles[23] == PageRole.SCHEDULE    # page 24: penalty table
    assert roles[24] == PageRole.BACK_MATTER  # page 25: Statement of Objects


BNSS = Path("data/raw/bnss_2023.pdf")


@pytest.mark.skipif(not BNSS.exists(), reason="Act PDFs are not stored in git")
def test_bnss_schedules():
    rows = scan_pdf(BNSS, "BNSS")
    schedule = {row.page_num: row.schedule for row in rows}
    assert schedule[157] is None        # last page of the law itself
    assert schedule[158] == "FIRST"     # offences table starts
    assert schedule[189] == "FIRST"     # still the offences table
    assert schedule[190] == "SECOND"    # forms start
    assert schedule[249] == "SECOND"    # last page: still forms


@pytest.mark.skipif(not BNSS.exists(), reason="Act PDFs are not stored in git")
def test_bnss_route_counts():
    rows = scan_pdf(BNSS, "BNSS")
    counts = Counter(triage(row).value for row in rows)
    assert counts == {"first_page": 1,
                      "gazette_body": 156, "table": 32, "skip": 60}


@pytest.mark.skipif(not BNS.exists(), reason="Act PDFs are not stored in git")
def test_bns_page_41_side_titles_separated():
    with pdfplumber.open(BNS) as pdf:
        elements = parse_gazette_page(pdf.pages[40], "BNS", 41)
    law = [e.text for e in elements if e.kind == ElementKind.LAW_LINE]
    titles = [e.text for e in elements if e.kind == ElementKind.SIDE_TITLE]
    assert "endangering" in titles
    line_125 = next(t for t in law if t.startswith("125."))
    assert line_125.endswith("or the")          # "Act" no longer glued on
    assert not any("GAZETTE" in e.text for e in elements)  # header gone


@pytest.mark.skipif(not BNS.exists(), reason="Act PDFs are not stored in git")
def test_bns_page_38_citation_and_title():
    with pdfplumber.open(BNS) as pdf:
        elements = parse_gazette_page(pdf.pages[37], "BNS", 38)
    kinds = {e.text: e.kind for e in elements}
    assert kinds["37 of 1967."] == ElementKind.CITATION
    assert kinds["Hurt."] == ElementKind.SIDE_TITLE


BSA = Path("data/raw/bsa_2023.pdf")
GAZETTE_FILES = {"BNS": BNS, "BNSS": BNSS, "BSA": BSA}


@pytest.mark.skipif(not BSA.exists(), reason="Act PDFs are not stored in git")
@pytest.mark.parametrize("act", ["BNS", "BNSS", "BSA"])
def test_first_page(act):
    with pdfplumber.open(GAZETTE_FILES[act]) as pdf:
        info, elements = parse_first_page(pdf.pages[0], act)
    assert info.title.startswith("THE BHARATIYA")
    assert info.act_number.endswith("of 2023")
    # raw 'B E it enacted'; clean step merges small caps
    assert is_enactment(elements[0].text)
    assert not any(
        "GAZETTE" in e.text or "general information" in e.text for e in elements)


DPDP_PDF = Path("data/raw/dpdp_2023.pdf")


@pytest.mark.skipif(not DPDP_PDF.exists(), reason="Act PDFs are not stored in git")
def test_dpdp_page_5_header_and_footnote():
    with pdfplumber.open(DPDP_PDF) as pdf:
        info, elements = parse_single_column_page(pdf.pages[4], "DPDP", 5)
    assert info is not None
    assert info.act_number == "22 of 2023"
    assert info.enacted_on == "11th August, 2023"
    assert is_enactment(elements[0].text)
    footnotes = " ".join(
        e.text for e in elements if e.kind == ElementKind.FOOTNOTE)
    assert "13th November, 2025" in footnotes
    law = " ".join(e.text for e in elements if e.kind == ElementKind.LAW_LINE)
    assert "Eighteen Months" not in law


@pytest.mark.skipif(not DPDP_PDF.exists(), reason="Act PDFs are not stored in git")
def test_dpdp_page_12_page_number_dropped_heading_kept():
    with pdfplumber.open(DPDP_PDF) as pdf:
        info, elements = parse_single_column_page(pdf.pages[11], "DPDP", 12)
    assert info is None
    assert not any(e.text == "12" for e in elements)
    heading = next(e for e in elements if "IGHTS AND DUTIES" in e.text)
    assert heading.kind == ElementKind.LAW_LINE      # small caps, but not a footnote


BNS_PDF = Path("data/raw/bns_2023.pdf")


@pytest.mark.skipif(not BNS_PDF.exists(), reason="Act PDFs are not stored in git")
def test_bns_last_page_drops_signature_block():
    with pdfplumber.open(BNS_PDF) as pdf:
        elements = parse_gazette_page(pdf.pages[101], "BNS", 102)
    text = " ".join(e.text for e in elements)
    assert text.startswith("Of breach of contract")
    assert "DIWAKAR" not in text and "UPLOADED" not in text
