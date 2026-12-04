import re
from bisect import bisect_right
from collections import Counter
from typing import Any

from pdfplumber.page import Page

from legal_rag.ingestion.parse import group_lines
from legal_rag.ingestion.parse_models import TableRow

# Usual x where each column starts, per (act, schedule). Each page is
# measured near these points, because columns shift between pages and rows.
TABLE_STARTS: dict[tuple[str, str], list[float]] = {
    ("BNSS", "FIRST"): [58, 94, 192, 286, 372, 451],
    ("DPDP", "THE"): [132, 166, 406],
}
# Columns shift a little left (max 3 pt) but a lot right (up to 18 pt).
SEARCH_LEFT = 4
SEARCH_RIGHT = 20

# From this column on, a cell line never starts with a number (fixed phrases
# like "Non-cognizable."). A stray number belongs to the column on its left.
NO_NUMBER_FROM: dict[tuple[str, str], int] = {
    ("BNSS", "FIRST"): 3,
}

# Gap between line tops that starts a new row even without a number:
# wrapped lines are 9-10 pt apart, a new version of a section 13-18 pt.
ROW_GAP: dict[tuple[str, str], float] = {
    ("BNSS", "FIRST"): 11.5,
    ("DPDP", "THE"): 16,
}

# The column-number row under the headings: "1 2 3 ..." or "(1) (2) (3)"
COLUMN_NUMBERS = re.compile(r"^\(?1\)?\s+\(?2\)?\s+\(?3\)?")


def table_band(page: Page, words: list[dict[str, Any]]) -> tuple[float, float] | None:
    """Top and bottom of the data: the first two drawn lines below the
    column-number row."""
    number_row = next(
        (line for line in group_lines(words)
         if COLUMN_NUMBERS.match(line.text)), None
    )
    if number_row is None:
        return None
    below = sorted(float(line["top"])
                   for line in page.lines if line["top"] > number_row.top)
    if len(below) < 2:
        return None
    return below[0], below[1]


def page_edges(words: list[dict[str, Any]], starts: list[float]) -> list[float]:
    """Measure where each column really starts on this page: the most common
    word x near each usual start. The edge sits 2 points left of it."""
    edges = []
    for start in starts:
        near = [round(w["x0"]) for w in words
                if start - SEARCH_LEFT <= w["x0"] <= start + SEARCH_RIGHT]
        real_start = Counter(near).most_common(1)[0][0] if near else start
        edges.append(real_start - 2)
    edges[0] = 0   # the first column takes everything on the left
    return edges


def column_of(x0: float, edges: list[float]) -> int:
    """Index of the column a word starting at x0 falls in."""
    return max(bisect_right(edges, x0) - 1, 0)


def parse_table_page(page: Page, act: str, page_num: int, schedule: str) -> list[TableRow]:
    """Cut one schedule page into rows. A row starts when the first column
    has text, or after a bigger vertical gap (a new version of the same
    section, which inherits the section number above)."""
    words = page.extract_words(x_tolerance=1)
    band = table_band(page, words)
    if band is None:
        raise ValueError(f"{act} page {page_num}: table band not found")
    top, bottom = band

    band_words = [w for w in words if top < w["top"] < bottom]
    edges = page_edges(band_words, TABLE_STARTS[(act, schedule)])

    rows: list[tuple[list[list[str]], bool]] = []   # (cells, is_continuation)
    previous_top: float | None = None
    for line in group_lines(band_words):
        cells: list[list[str]] = [[] for _ in edges]
        for w in line.words:
            cells[column_of(w["x0"], edges)].append(w["text"])
        for i in range(NO_NUMBER_FROM.get((act, schedule), len(cells)), len(cells)):
            if cells[i] and cells[i][0].isdigit():
                cells[i - 1].append(cells[i].pop(0))

        gap = line.top - previous_top if previous_top is not None else 0
        previous_top = line.top

        # numbered row (or page start)
        if cells[0] or not rows:
            rows.append((cells, not cells[0]))
        elif gap > ROW_GAP[(act, schedule)]:              # new version, same section
            cells[0] = list(rows[-1][0][0])
            rows.append((cells, rows[-1][1]))
        else:                                             # wrapped line, same row
            for i, cell in enumerate(cells):
                rows[-1][0][i].extend(cell)

    return [
        TableRow(act=act, page_num=page_num, schedule=schedule,
                 cells=[" ".join(cell) for cell in cells], is_continuation=cont)
        for cells, cont in rows
    ]
