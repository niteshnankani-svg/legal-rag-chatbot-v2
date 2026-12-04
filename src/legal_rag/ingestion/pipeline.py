"""Pipeline: run scan -> triage -> parse -> clean for one Act.

What: one place that routes every page and returns the Act's cleaned pieces.
Why: stitch, tests and later steps all need the same routing; writing that
     loop once keeps them from drifting apart.
Fails: a page routed to REVIEW or EXPENSIVE raises, so nothing is lost silently.
"""
from pathlib import Path

import pdfplumber

from legal_rag.ingestion.clean import clean_element, clean_row
from legal_rag.ingestion.parse import (
    parse_first_page,
    parse_gazette_page,
    parse_single_column_page,
)
from legal_rag.ingestion.parse_models import Element, TableRow
from legal_rag.ingestion.scan import scan_pdf
from legal_rag.ingestion.scan_models import Route
from legal_rag.ingestion.table import (
    INLINE_TABLES,
    parse_inline_table,
    parse_table_page,
)
from legal_rag.ingestion.triage import triage


def load_act(path: Path, act: str) -> tuple[list[Element], list[TableRow]]:
    """All cleaned lines and table rows of one Act, in page order."""
    elements: list[Element] = []
    rows: list[TableRow] = []
    with pdfplumber.open(path) as pdf:
        for scan in scan_pdf(path, act):
            route = triage(scan)
            page = pdf.pages[scan.page_num - 1]
            if route == Route.GAZETTE_BODY:
                skip = None
                if (act, scan.page_num) in INLINE_TABLES:
                    table, skip = parse_inline_table(page, act, scan.page_num)
                    rows += [clean_row(r) for r in table]
                body = parse_gazette_page(page, act, scan.page_num, skip=skip)
                elements += [clean_element(e) for e in body]
            elif route == Route.FIRST_PAGE:
                _, first = parse_first_page(page, act)
                elements += [clean_element(e) for e in first]
            elif route == Route.SINGLE_COLUMN:
                _, single = parse_single_column_page(page, act, scan.page_num)
                elements += [clean_element(e) for e in single]
            elif route == Route.TABLE:
                rows += [clean_row(r) for r in
                         parse_table_page(page, act, scan.page_num, scan.schedule or "")]
            elif route in (Route.REVIEW, Route.EXPENSIVE):
                raise ValueError(
                    f"{act} page {scan.page_num}: routed to {route.value}")
    return elements, rows
