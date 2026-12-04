"""Data shapes for parsing (Step 4).

What: one Element per line of text, labelled by what it is.
Why: later steps need each line's kind, page and position, not one big string.
Fails: Pydantic rejects empty text, negative positions and unknown fields.
"""
import re
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

ACT_NUMBER = re.compile(r"NO\.\s*(\d+)\s+OF\s+(\d{4})")
ACT_DATE = re.compile(r"^\[(.+?)\.?\]$")


class ElementKind(str, Enum):
    LAW_LINE = "law_line"      # a line of the law itself (law band)
    SIDE_TITLE = "side_title"  # section title from the outer margin
    CITATION = "citation"      # margin note like "37 of 1967."
    # small-type note at the bottom (e.g. DPDP commencement dates)
    FOOTNOTE = "footnote"


class Element(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    act: str
    page_num: int = Field(ge=1)
    kind: ElementKind
    text: str = Field(min_length=1)
    top: float = Field(ge=0)
    x0: float = Field(ge=0)


class ActInfo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    act: str
    title: str = Field(min_length=1)
    act_number: str = Field(pattern=r"^\d+ of \d{4}$")   # e.g. "46 of 2023"
    # as printed: "25th December, 2023"
    enacted_on: str = Field(min_length=1)
    long_title: str = Field(min_length=1)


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


class TableRow(BaseModel):
    """One row of a schedule table. Cells are joined across lines; a row
    that starts a page with no number is a continuation from the last page."""
    model_config = ConfigDict(extra="forbid", frozen=True)

    act: str
    page_num: int = Field(ge=1)
    schedule: str
    cells: list[str]
    is_continuation: bool = False
