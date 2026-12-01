from collections import Counter
from legal_rag.ingestion.triage import triage
from pathlib import Path

import pytest

from legal_rag.ingestion.scan import scan_pdf
from legal_rag.ingestion.scan_models import PageRole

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
