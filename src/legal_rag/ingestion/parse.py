"""Parse (Step 4): turn a page into labelled Elements.

What: group positioned words into lines, then label each line by region.
Why: a word belongs to the region where it starts (x0), the same rule
     the scan measured, so no word is ever cut in half.
Fails: a Gazette page without a rule line raises; triage should have sent it to REVIEW.
"""
from typing import Any, NamedTuple
import re
from typing import Any, NamedTuple

from pdfplumber.page import Page

from legal_rag.ingestion.parse_models import Element, ElementKind
from legal_rag.ingestion.scan import LAW_LEFT_X, LAW_RIGHT_X, RULE_LINE_MAX_TOP

CITATION = re.compile(r"\d+ of \d{4}\.?")


class Line(NamedTuple):
    top: float
    x0: float
    text: str


def group_lines(words: list[dict[str, Any]], tolerance: float = 3.0) -> list[Line]:
    """Group positioned words into lines. Words whose tops are within
    `tolerance` points share a line, and are read left to right."""
    groups: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda w: w["top"]):
        if groups and abs(word["top"] - groups[-1][0]["top"]) <= tolerance:
            groups[-1].append(word)
        else:
            groups.append([word])
    lines = []
    for group in groups:
        group.sort(key=lambda w: w["x0"])
        lines.append(
            Line(
                top=min(w["top"] for w in group),
                x0=group[0]["x0"],
                text=" ".join(w["text"] for w in group),
            )
        )
    return lines


def rule_line_bottom(words: list[dict[str, Any]]) -> float | None:
    """Bottom edge of the header rule line, or None if the page has none."""
    for w in words:
        if w["text"].startswith("_____") and w["top"] < RULE_LINE_MAX_TOP:
            return float(w["bottom"])
    return None


def words_to_elements(words: list[dict[str, Any]], act: str, page_num: int) -> list[Element]:
    """Split words into law band / left margin / right margin by where each
    word starts, group each region into lines, and label every line."""
    regions = {
        "law": [w for w in words if LAW_LEFT_X <= w["x0"] < LAW_RIGHT_X],
        "left": [w for w in words if w["x0"] < LAW_LEFT_X],
        "right": [w for w in words if w["x0"] >= LAW_RIGHT_X],
    }
    elements: list[Element] = []
    for region, region_words in regions.items():
        for line in group_lines(region_words):
            if region == "law":
                kind = ElementKind.LAW_LINE
            elif CITATION.fullmatch(line.text):
                kind = ElementKind.CITATION
            else:
                kind = ElementKind.SIDE_TITLE
            elements.append(
                Element(act=act, page_num=page_num, kind=kind,
                        text=line.text, top=line.top, x0=line.x0)
            )
    return sorted(elements, key=lambda e: (e.top, e.x0))


def parse_gazette_page(page: Page, act: str, page_num: int) -> list[Element]:
    """Parse a Gazette body page: drop everything above the rule line, then label the rest."""
    words = page.extract_words(x_tolerance=1)
    rule_bottom = rule_line_bottom(words)
    if rule_bottom is None:
        raise ValueError(
            f"{act} page {page_num}: no rule line, should be routed to REVIEW")
    below = [w for w in words if w["top"] > rule_bottom]
    return words_to_elements(below, act, page_num)

    elements: list[Element] = []
    for region, region_words in regions.items():
        for line in group_lines(region_words):
            if region == "law":
                kind = ElementKind.LAW_LINE
            elif CITATION.fullmatch(line.text):
                kind = ElementKind.CITATION
            else:
                kind = ElementKind.SIDE_TITLE
            elements.append(
                Element(act=act, page_num=page_num, kind=kind,
                        text=line.text, top=line.top, x0=line.x0)
            )
    return sorted(elements, key=lambda e: (e.top, e.x0))
