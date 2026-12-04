"""Triage (Step 3): decide which handling route each page takes.

What: one Route per page, from the scan's signals.
Why: every rule below comes from a measured Step 1 finding (see DECISIONS.md).
Fails: a page no rule covers goes to REVIEW; nothing is dropped silently.
"""
import logging
from collections import Counter
from pathlib import Path

from legal_rag.ingestion.scan import ACTS, scan_pdf, write_report
from legal_rag.ingestion.scan_models import PageRole, PageScan, Route

logger = logging.getLogger(__name__)

GAZETTE_ACTS = {"BNS", "BNSS", "BSA", "DPDP"}
# none today; India Code layout kept for future Acts
SINGLE_COLUMN_ACTS: set[str] = set()

SCHEDULE_ROUTES: dict[tuple[str, str], Route] = {
    ("BNSS", "FIRST"): Route.TABLE,   # offences table
    ("BNSS", "SECOND"): Route.SKIP,   # forms (D13)
    ("BSA", "THE"): Route.SKIP,       # Section 63 certificate form (D22)
    ("DPDP", "THE"): Route.TABLE,     # penalties table
}


def triage(row: PageScan) -> Route:
    """Pick one route for a page. Rules are checked top to bottom; first match wins."""
    if row.char_count == 0 or row.garbled_count > 0:
        return Route.EXPENSIVE
    if row.role in (PageRole.FRONT_MATTER, PageRole.BACK_MATTER):
        return Route.SKIP
    if row.role == PageRole.TOC:
        return Route.REFERENCE
    if row.role == PageRole.SCHEDULE:
        return SCHEDULE_ROUTES.get((row.act, row.schedule or ""), Route.REVIEW)
    if row.act in GAZETTE_ACTS:
        if row.page_num == 1:
            return Route.FIRST_PAGE
        if not row.has_rule_line:
            return Route.REVIEW
        return Route.GAZETTE_BODY
    if row.act in SINGLE_COLUMN_ACTS:
        return Route.SINGLE_COLUMN
    return Route.REVIEW


def main() -> None:
    """Scan and triage all four Acts; log route counts and write the report."""
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    raw = Path("data/raw")
    all_rows: list[PageScan] = []
    for act, filename in ACTS.items():
        rows = scan_pdf(raw / filename, act)
        counts: Counter[str] = Counter()
        for row in rows:
            route = triage(row)
            row.route = route
            counts[route.value] += 1
        logger.info("%s: %s", act, dict(counts))
        all_rows.extend(rows)
    write_report(all_rows, Path("reports/triage.csv"))


if __name__ == "__main__":
    main()
