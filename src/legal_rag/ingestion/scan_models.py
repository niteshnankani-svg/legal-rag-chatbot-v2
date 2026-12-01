from enum import Enum

from pydantic import BaseModel, Field


class Marker(str, Enum):
    ABBREVIATIONS = "abbreviations"
    TOC_START = "toc_start"
    ENACTMENT = "enactment"
    SCHEDULE_START = "schedule_start"
    OBJECTS = "objects"


class PageRole(str, Enum):
    FRONT_MATTER = "front_matter"
    TOC = "toc"
    BODY = "body"
    SCHEDULE = "schedule"
    BACK_MATTER = "back_matter"


class Route(str, Enum):
    SKIP = "skip"                    # not law: front/back matter, forms
    # table of contents: only used to check section counts
    REFERENCE = "reference"
    FIRST_PAGE = "first_page"        # Gazette page 1: cut masthead, save metadata
    GAZETTE_BODY = "gazette_body"    # rule-line header cut + three-column crop
    SINGLE_COLUMN = "single_column"  # DPDP body: header cut only, no crop
    # schedule tables (BNSS offences, DPDP penalties)
    TABLE = "table"
    # breaks a rule (e.g. no rule line): a person checks it
    REVIEW = "review"
    # needs OCR / vision parser (none for these four Acts)
    EXPENSIVE = "expensive"


class PageScan(BaseModel):
    act: str
    page_num: int = Field(ge=1)
    char_count: int = Field(ge=0)
    word_count: int = Field(ge=0)
    long_token_ratio: float = Field(ge=0.0, le=1.0)
    garbled_count: int = Field(ge=0)
    section_starts: int = Field(ge=0)
    left_margin_words: int = Field(ge=0)
    right_margin_words: int = Field(ge=0)
    rotated_chars: int = Field(ge=0)
    markers: list[Marker]
    role: PageRole | None = None
    schedule_heading: str | None = None
    route: Route | None = None
    schedule: str | None = None
