import re
from bisect import bisect_right
from collections import Counter
from typing import Any, NamedTuple

from pdfplumber.page import Page

from legal_rag.ingestion.parse import group_lines
from legal_rag.ingestion.parse_models import TableRow


class TableSpec(NamedTuple):
    """Settings for one table on a schedule page."""
    name: str                      # label stored on each row, e.g. "FIRST-II"
    starts: list[float]            # usual x where each column starts
    # gap (pt) between line tops that starts a new row
    row_gap: float
    number_starts_row: bool = True  # a number in column 1 starts a row
    no_number_from: int | None = None  # from this column, a leading number moves left
    # measure edges per page (False for tiny tables)
    measure: bool = True


# One list per schedule: the tables in the order they appear on a page.
TABLES: dict[tuple[str, str], list[TableSpec]] = {
    ("BNSS", "FIRST"): [
        TableSpec("FIRST", [58, 94, 192, 286, 372, 451],
                  11.5, no_number_from=3),
        TableSpec("FIRST-II", [57, 320, 413, 478], 11.5,
                  number_starts_row=False, measure=False),
    ],
    ("DPDP", "THE"): [
        TableSpec("THE", [132, 166, 406], 16),
    ],
}

# Columns shift a little left (max 3 pt) but a lot right (up to 18 pt).
SEARCH_LEFT = 4
SEARCH_RIGHT = 20

# The column-number row under the headings: "1 2 3 ..." or "(1) (2) (3)"
COLUMN_NUMBERS = re.compile(r"^\(?1\)?\s+\(?2\)?\s+\(?3\)?")


def table_bands(page: Page, words: list[dict[str, Any]]) -> list[tuple[float, float]]:
    """One (top, bottom) per table on the page: the first two drawn lines
    below each column-number row."""
    bands = []
    for line in group_lines(words):
        if COLUMN_NUMBERS.match(line.text):
            below = sorted(float(rule["top"])
                           for rule in page.lines if rule["top"] > line.top)
            if len(below) >= 2:
                bands.append((below[0], below[1]))
    return bands


def page_edges(words: list[dict[str, Any]], spec: TableSpec) -> list[float]:
    """Where each column starts on this page. Measured tables use the most
    common word x near each usual start; the edge sits 2 points left of it."""
    edges = []
    for start in spec.starts:
        near = [round(w["x0"]) for w in words
                if start - SEARCH_LEFT <= w["x0"] <= start + SEARCH_RIGHT]
        real_start = (Counter(near).most_common(1)[0][0]
                      if spec.measure and near else start)
        edges.append(real_start - 2)
    edges[0] = 0   # the first column takes everything on the left
    return edges


def column_of(x0: float, edges: list[float]) -> int:
    """Index of the column a word starting at x0 falls in."""
    return max(bisect_right(edges, x0) - 1, 0)


def parse_band(words: list[dict[str, Any]], spec: TableSpec,
               act: str, page_num: int) -> list[TableRow]:
    """Cut one table into rows."""
    edges = page_edges(words, spec)
    rows: list[tuple[list[list[str]], bool]] = []   # (cells, is_continuation)
    previous_top: float | None = None
    for line in group_lines(words):
        cells: list[list[str]] = [[] for _ in edges]
        for w in line.words:
            cells[column_of(w["x0"], edges)].append(w["text"])
        if spec.no_number_from is not None:
            for i in range(spec.no_number_from, len(cells)):
                if cells[i] and cells[i][0].isdigit():
                    cells[i - 1].append(cells[i].pop(0))

        gap = line.top - previous_top if previous_top is not None else 0
        previous_top = line.top

        if not rows or (spec.number_starts_row and cells[0]):   # new row
            rows.append((cells, spec.number_starts_row and not cells[0]))
        elif gap > spec.row_gap:                                  # new version
            if spec.number_starts_row:
                # same section
                cells[0] = list(rows[-1][0][0])
            rows.append((cells, rows[-1][1]))
        else:                                                     # wrapped line
            for i, cell in enumerate(cells):
                rows[-1][0][i].extend(cell)

    return [
        TableRow(act=act, page_num=page_num, schedule=spec.name,
                 cells=[" ".join(cell) for cell in cells], is_continuation=cont)
        for cells, cont in rows
    ]


def parse_table_page(page: Page, act: str, page_num: int, schedule: str) -> list[TableRow]:
    """Parse every table on a schedule page, in order."""
    words = page.extract_words(x_tolerance=1)
    bands = table_bands(page, words)
    if not bands:
        raise ValueError(f"{act} page {page_num}: table band not found")
    rows: list[TableRow] = []
    for (top, bottom), spec in zip(bands, TABLES[(act, schedule)]):
        band_words = [w for w in words if top < w["top"] < bottom]
        rows.extend(parse_band(band_words, spec, act, page_num))
    return rows


# Tables printed inside a section on normal body pages (BNSS section 359:
# who may compound an offence). Measured: only these 4 pages in all four Acts
# have a column-number row on a body page.
INLINE_TABLES: dict[tuple[str, int], str] = {
    ("BNSS", 108): "359(1)",   # compoundable without the Court's permission
    ("BNSS", 109): "359(1)",
    ("BNSS", 110): "359(1)",
    ("BNSS", 111): "359(2)",   # compoundable with the Court's permission
}
# Fixed edges: offence text ends by x=241, section numbers start at 259,
# the last column starts at 357.
INLINE_EDGES = [0, 250, 330]
HEADER_BOX_HEIGHT = 60   # the column-heading box sits within 60 pt above the number row


def parse_inline_table(page: Page, act: str, page_num: int) -> tuple[list[TableRow], tuple[float, float]]:
    """Cut the table out of a body page. Returns its rows and the (top, bottom)
    stretch of the page it covers, so the body parser can skip that stretch.
    A row starts on the line that has a section number in column 2."""
    words = page.extract_words(x_tolerance=1)
    number_row = next(line for line in group_lines(words)
                      if COLUMN_NUMBERS.match(line.text))
    above = [float(r["top"]) for r in page.lines
             if number_row.top - HEADER_BOX_HEIGHT < r["top"] < number_row.top]
    below = sorted(float(r["top"])
                   for r in page.lines if r["top"] > number_row.top)
    box_top = min(above, default=number_row.top)
    top = below[0]
    bottom = below[1] if len(below) > 1 else float(
        page.height)   # p108: runs to the page end

    rows: list[list[list[str]]] = []
    for line in group_lines([w for w in words if top < w["top"] < bottom]):
        cells: list[list[str]] = [[] for _ in INLINE_EDGES]
        for w in line.words:
            cells[column_of(w["x0"], INLINE_EDGES)].append(w["text"])
        if cells[1] or not rows:                  # section number => new row
            rows.append(cells)
        else:
            for i, cell in enumerate(cells):
                rows[-1][i].extend(cell)

    table = [
        TableRow(act=act, page_num=page_num, schedule=INLINE_TABLES[(act, page_num)],
                 cells=[" ".join(cell) for cell in cells])
        for cells in rows
    ]
    return table, (box_top - 1, bottom)
