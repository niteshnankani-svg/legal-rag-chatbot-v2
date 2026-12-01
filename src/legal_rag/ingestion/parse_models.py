"""Data shapes for parsing (Step 4).

What: one Element per line of text, labelled by what it is.
Why: later steps need each line's kind, page and position, not one big string.
Fails: Pydantic rejects empty text, negative positions and unknown fields.
"""
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class ElementKind(str, Enum):
    LAW_LINE = "law_line"      # a line of the law itself (law band)
    SIDE_TITLE = "side_title"  # section title from the outer margin
    CITATION = "citation"      # margin note like "37 of 1967."


class Element(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    act: str
    page_num: int = Field(ge=1)
    kind: ElementKind
    text: str = Field(min_length=1)
    top: float = Field(ge=0)
    x0: float = Field(ge=0)
