"""Parse (Step 4): turn a page into labelled Elements.

What: group positioned words into lines, then label each line by region.
Why: a word belongs to the region where it starts (x0), the same rule
     the scan measured, so no word is ever cut in half.
Fails: a Gazette page without a rule line raises; triage should have sent it to REVIEW.
"""
import re
from typing import Any, NamedTuple

from pdfplumber.page import Page

from legal_rag.ingestion.parse_models import ActInfo, Element, ElementKind
from legal_rag.ingestion.scan import LAW_LEFT_X, LAW_RIGHT_X, RULE_LINE_MAX_TOP

MASTHEAD_END = "published for general information"
ENACTMENT_START = "be it enacted"
END_OF_ACT = "\u2014" * 4   # four em dashes: the line before the signatory


CITATION = re.compile(r"\d+ of \d{4}\.?")
ACT_NUMBER = re.compile(r"N\s*O\s*\.\s*(\d+)\s+OF\s+(\d{4})")
ACT_DATE = re.compile(r"^\[(.+?)\.?\]$")
PAGE_NUMBER_MIN_TOP = 770  # DPDP page numbers sit at 781.9; law never goes below 757
# footnote text is 9.0; small-caps chapter titles 9.7; law 11.0
FOOTNOTE_MAX_SIZE = 9.5
# footnotes are at the bottom; keeps tiny superscripts in the law
FOOTNOTE_MIN_TOP = 650


class Line(NamedTuple):
    top: float
    x0: float
    text: str
    words: tuple[dict[str, Any], ...] = ()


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
                words=tuple(group)
            )
        )
    return lines


def rule_line_bottom(page: Page, words: list[dict[str, Any]]) -> float | None:
    """Bottom of the header rule near the top of the page. It can be typed
    underscores, a drawn line, or a thin rectangle (BNS p102). With a double
    line, the lower one counts."""
    bottoms = [float(w["bottom"]) for w in words
               if w["text"].startswith("_____") and w["top"] < RULE_LINE_MAX_TOP]
    bottoms += [float(line["bottom"]) for line in page.lines
                if line["top"] < RULE_LINE_MAX_TOP and line["x1"] - line["x0"] > 200]
    bottoms += [float(rect["bottom"]) for rect in page.rects
                if rect["top"] < RULE_LINE_MAX_TOP and rect["x1"] - rect["x0"] > 200
                and rect["height"] < 2]
    return max(bottoms) if bottoms else None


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


def parse_gazette_page(
    page: Page, act: str, page_num: int, skip: tuple[float, float] | None = None
) -> list[Element]:
    """Parse a Gazette body page: drop everything above the rule line and,
    on the Act's last page, everything from the end-of-Act dash line down.
    `skip` is a (top, bottom) stretch already taken by a table parser."""
    words = page.extract_words(x_tolerance=1)
    rule_bottom = rule_line_bottom(page, words)
    if rule_bottom is None:
        raise ValueError(
            f"{act} page {page_num}: no rule line, should be routed to REVIEW")
    end = min((w["top"]
              for w in words if w["text"].startswith(END_OF_ACT)), default=None)
    below = [w for w in words
             if w["top"] > rule_bottom and (end is None or w["top"] < end)
             and not (skip and skip[0] <= w["top"] <= skip[1])]
    return words_to_elements(below, act, page_num)


def read_act_info(act: str, header: list[str]) -> ActInfo:
    """Read title, Act number, date and long title from the lines
    between the masthead and 'BE it enacted'."""
    number_match = None
    date_match = None
    long_title: list[str] = []
    for line in header:
        if number_match is None:
            number_match = ACT_NUMBER.search(line)
        if date_match is None:
            date_match = ACT_DATE.match(line)
        if line.startswith("An Act") or long_title:
            long_title.append(line)
    if not header or number_match is None or date_match is None or not long_title:
        raise ValueError(
            f"{act}: could not read the Act header from {header!r}")
    return ActInfo(
        act=act,
        title=header[0],
        act_number=f"{number_match.group(1)} of {number_match.group(2)}",
        enacted_on=date_match.group(1),
        long_title=" ".join(long_title),
    )


def parse_first_page(page: Page, act: str) -> tuple[ActInfo, list[Element]]:
    """Parse page 1 of a Gazette Act: skip the masthead, read the Act header
    into ActInfo, and label everything from 'BE it enacted' onward."""
    words = page.extract_words(x_tolerance=1)
    lines = group_lines(words)
    masthead_end = next(
        (line for line in lines if MASTHEAD_END in line.text), None)
    enactment = next(
        (line for line in lines if line.text.lower().startswith(ENACTMENT_START)), None
    )
    if masthead_end is None or enactment is None:
        raise ValueError(
            f"{act} page 1: masthead end or enactment line not found")
    header = [line.text for line in lines if masthead_end.top <
              line.top < enactment.top]
    info = read_act_info(act, header)
    law_words = [w for w in words if w["top"] >= enactment.top]
    return info, words_to_elements(law_words, act, 1)


def is_enactment(text: str) -> bool:
    """True for 'BE it enacted', even when small caps split it ('B E it enacted')."""
    return "beitenacted" in text.replace(" ", "").lower()


def parse_single_column_page(
    page: Page, act: str, page_num: int
) -> tuple[ActInfo | None, list[Element]]:
    """Parse a single-column (India Code) page: drop the page number, keep
    small-type bottom text as footnotes, read the Act header if the page has
    'BE it enacted', and treat everything else as law."""
    words = page.extract_words(x_tolerance=1, extra_attrs=["size"])

    # 1. drop the page number
    words = [w for w in words
             if not (w["top"] >= PAGE_NUMBER_MIN_TOP and w["text"].isdigit())]

    # 2. Act header, only on the page where the law starts
    info = None
    enactment = next(
        (line for line in group_lines(words)
         if is_enactment(line.text)), None
    )
    if enactment is not None:
        header = [line.text for line in group_lines(
            words) if line.top < enactment.top]
        info = read_act_info(act, header)
        words = [w for w in words if w["top"] >= enactment.top]

        # 3. footnote = a bottom line where EVERY word is small type.
    #    Small-caps headings mix big and small letters, so they stay law.
    elements: list[Element] = []
    for line in group_lines(words):
        small = all(w["size"] < FOOTNOTE_MAX_SIZE for w in line.words)
        kind = (ElementKind.FOOTNOTE if small and line.top >= FOOTNOTE_MIN_TOP
                else ElementKind.LAW_LINE)
        elements.append(
            Element(act=act, page_num=page_num, kind=kind,
                    text=line.text, top=line.top, x0=line.x0)
        )
    return info, sorted(elements, key=lambda e: (e.top, e.x0))
