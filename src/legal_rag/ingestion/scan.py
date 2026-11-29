from pathlib import Path
import pdfplumber
from pdfplumber.page import Page
from legal_rag.ingestion.scan_models import PageScan
from legal_rag.ingestion.text_signals import (
    assign_roles,
    count_section_starts,
    garbled_count,
    long_token_ratio,
    page_markers,
)


def scan_page(page: Page, act: str, page_num: int, x_tolreance: float = 3) -> PageScan:
    """Return a PageScan for this page."""
    text = page.extract_text(x_tolerance=x_tolreance) or ""
    words = text.split()
    markers = page_markers(text)
    return PageScan(
        act=act,
        page_num=page_num,
        char_count=len(text),
        word_count=len(words),
        long_token_ratio=long_token_ratio(words),
        garbled_count=garbled_count(text),
        section_starts=count_section_starts(text),
        markers=markers,
    )


def scan_pdf(path: Path, act: str, x_tolrenace: float = 3) -> list[PageScan]:
    """Scan a PDF file and return a list of PageScan objects."""
    with pdfplumber.open(path) as pdf:
        rows = [
            scan_page(page, act, page_num, x_tolrenace)
            for page_num, page in enumerate(pdf.pages, start=1)
        ]
    roles = assign_roles([row.markers for row in rows])
    for row, role in zip(rows, roles):
        row.role = role
    return rows
