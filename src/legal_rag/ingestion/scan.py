"""Page scan (Step 1): measure every page of an Act PDF.

What: turn each PDF page into a PageScan row of quality signals.
Why: triage (Step 3) routes pages by these numbers, not by guesswork.
Fails: a page with no text layer gives char_count 0, never an exception.
"""
import logging
import csv
import logging
from pathlib import Path

import pdfplumber
from pdfplumber.page import Page

from legal_rag.ingestion.scan_models import PageScan
from legal_rag.ingestion.text_signals import (
    assign_roles,
    assign_schedules,
    count_section_starts,
    garbled_count,
    long_token_ratio,
    page_markers,
    schedule_heading,
)

logger = logging.getLogger(__name__)

# law text starts at or right of this x (measured on BNS)
LAW_LEFT_X = 110
LAW_RIGHT_X = 480        # anything starting at or beyond this x is margin
RULE_LINE_MAX_TOP = 100  # header rule line never sits lower than 68 (measured)


def scan_page(page: Page, act: str, page_num: int, x_tolerance: float = 1) -> PageScan:
    """Measure one PDF page. x_tolerance is pdfplumber's word-gap setting (D11)."""
    text = page.extract_text(x_tolerance=x_tolerance) or ""
    words = text.split()
    positioned = page.extract_words(x_tolerance=x_tolerance)
    left = sum(1 for w in positioned if w["x0"] < LAW_LEFT_X)
    right = sum(1 for w in positioned if w["x0"] >= LAW_RIGHT_X)
    typed_rule = any(
        w["text"].startswith("_____") and w["top"] < RULE_LINE_MAX_TOP for w in positioned
    )
    drawn_rule = any(
        line["top"] < RULE_LINE_MAX_TOP and line["x1"] - line["x0"] > 200 for line in page.lines
    )
    thin_rule = any(
        r["top"] < RULE_LINE_MAX_TOP and r["x1"] -
        r["x0"] > 200 and r["height"] < 2
        for r in page.rects
    )
    has_rule = typed_rule or drawn_rule or thin_rule
    heading = schedule_heading(text)
    return PageScan(
        act=act,
        page_num=page_num,
        char_count=len(page.chars),
        word_count=len(words),
        long_token_ratio=long_token_ratio(words),
        garbled_count=garbled_count(text),
        section_starts=count_section_starts(text),
        left_margin_words=left,
        right_margin_words=right,
        rotated_chars=sum(1 for c in page.chars if not c.get("upright", True)),
        has_rule_line=has_rule,
        markers=page_markers(text),
        schedule_heading=heading,
    )


def scan_pdf(path: Path, act: str, x_tolerance: float = 1) -> list[PageScan]:
    """Scan every page of one Act PDF, then assign roles and schedules in order."""
    with pdfplumber.open(path) as pdf:
        rows = [
            scan_page(page, act, num, x_tolerance)
            for num, page in enumerate(pdf.pages, start=1)
        ]
    roles = assign_roles([row.markers for row in rows])
    for row, role in zip(rows, roles):
        row.role = role
    schedules = assign_schedules([row.schedule_heading for row in rows], roles)
    for row, schedule in zip(rows, schedules):
        row.schedule = schedule
    return rows


def write_report(rows: list[PageScan], out_path: Path) -> None:
    """Write scan rows to a CSV file, one line per page."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(PageScan.model_fields))
        writer.writeheader()
        for row in rows:
            data = row.model_dump(mode="json")
            data["markers"] = "|".join(data["markers"])
            writer.writerow(data)


ACTS = {
    "BNS": "bns_2023.pdf",
    "BNSS": "bnss_2023.pdf",
    "BSA": "bsa_2023.pdf",
    "DPDP": "dpdp_2023_gazette.pdf",
}


def main() -> None:
    """Scan all four Acts at two word-gap settings and write one report each."""
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    raw = Path("data/raw")
    for tol in (3, 1):
        rows: list[PageScan] = []
        for act, filename in ACTS.items():
            rows.extend(scan_pdf(raw / filename, act, x_tolerance=tol))
            logger.info("scanned %s at x_tolerance=%s", act, tol)
        out = Path(f"reports/scan_tol{tol}.csv")
        write_report(rows, out)
        logger.info("wrote %s pages to %s", len(rows), out)


if __name__ == "__main__":
    main()
