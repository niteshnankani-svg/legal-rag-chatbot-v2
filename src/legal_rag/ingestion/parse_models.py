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


class BlockKind(str, Enum):
    # text before the first heading ("BE it enacted ...")
    PREAMBLE = "preamble"
    PART = "part"                # "PART I" (BSA)
    CHAPTER = "chapter"          # "CHAPTER I" + its capital-letter title
    SUBHEADING = "subheading"    # "Of hurt", "A.—Summons": groups a few sections
    SECTION = "section"          # one numbered section with its side title


class Block(BaseModel):
    """One piece of an Act after stitching: a heading or a whole section."""
    model_config = ConfigDict(extra="forbid", frozen=True)

    act: str
    kind: BlockKind
    number: str | None = None    # "192", "4A" for sections; "I", "XX" for chapters
    title: str = ""              # side title, chapter title or sub-heading text
    text: str = ""               # the law text, lines joined
    start_page: int = Field(ge=1)
    end_page: int = Field(ge=1)
    citations: list[str] = []    # margin notes like "10 of 1897."


class Section(BaseModel):
    """A section with its full address in the Act (Step 7)."""
    model_config = ConfigDict(extra="forbid", frozen=True)
    # sections this one refers to, e.g. ["BNS-122"] (Step 9)
    cross_refs: list[str] = []

    act: str
    number: str                      # "351", "4A"
    title: str                       # side title
    text: str
    start_page: int = Field(ge=1)
    end_page: int = Field(ge=1)
    citations: list[str] = []
    part: str | None = None          # "PART II" (BSA only)
    chapter_number: str              # "XIX"
    # "OF CRIMINAL INTIMIDATION, INSULT, ANNOYANCE, DEFAMATION, ETC."
    chapter_title: str
    subheading: str | None = None    # "Of defamation", "A.—Summons"

    @property
    def path(self) -> str:
        """Where the section lives, e.g. 'BNS > Chapter XIX > Of defamation > Section 356'."""
        parts = [self.act, self.part, f"Chapter {self.chapter_number}", self.subheading,
                 f"Section {self.number}"]
        return " > ".join(p for p in parts if p)


class ChunkKind(str, Enum):
    SECTION = "section"          # all or part of a section's text
    TABLE_ROW = "table_row"      # one row of a schedule or section table


class Chunk(BaseModel):
    """One searchable piece (Step 8). The section stays the unit of truth;
    a chunk is only how it gets searched. The metadata fields make it
    possible to filter, cite and display without reading the text."""
    model_config = ConfigDict(extra="forbid", frozen=True)

    # identity
    id: str                          # "BNS-196-2", "BNSS-FIRST-42"
    kind: ChunkKind
    ordinal: int = Field(ge=1)       # piece number within its section or table
    # where it lives (metadata)
    act: str                         # "BNS"
    part: str | None = None          # "PART II" (BSA only)
    chapter_number: str | None = None    # "XI"
    chapter_title: str | None = None     # "OF OFFENCES AGAINST THE STATE"
    subheading: str | None = None        # "Of defamation"
    # "BNS-196": the citation id, link to the whole section
    section_id: str | None = None
    section_number: str | None = None    # "196"
    # "Promoting enmity between different groups..."
    section_title: str | None = None
    subsections: list[str] = []          # ["(1)", "(2)"] covered by this piece
    schedule: str | None = None          # table rows: "FIRST", "359(1)", "THE"
    # table rows: sections they describe, e.g. ["BNS-303"]
    refers_to: list[str] = []
    start_page: int = Field(ge=1)
    end_page: int = Field(ge=1)
    # content
    header: str                      # address + title, embedded with the text
    text: str = Field(min_length=1)

    @property
    def embed_text(self) -> str:
        """What gets embedded and indexed: the header gives context to the text."""
        return f"{self.header}\n{self.text}"
