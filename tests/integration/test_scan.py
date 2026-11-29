from pathlib import Path

import pytest

from legal_rag.ingestion.scan import scan_pdf
from legal_rag.ingestion.scan_models import PageRole

DPDP = Path("data/raw/dpdp_2023.pdf")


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
