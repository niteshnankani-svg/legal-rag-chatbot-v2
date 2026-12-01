import pytest
from pydantic import ValidationError

from legal_rag.ingestion.parse_models import Element, ElementKind


def make_element(**overrides: object) -> Element:
    values: dict[str, object] = dict(
        act="BNS", page_num=41, kind=ElementKind.LAW_LINE,
        text="125. Whoever does any act so rashly", top=412.6, x0=142.0,
    )
    values.update(overrides)
    return Element(**values)  # type: ignore[arg-type]


def test_valid_element():
    assert make_element().kind == ElementKind.LAW_LINE


def test_empty_text_rejected():
    with pytest.raises(ValidationError):
        make_element(text="")


def test_unknown_field_rejected():
    with pytest.raises(ValidationError):
        make_element(pgae_num=41)


def test_element_cannot_be_changed():
    element = make_element()
    with pytest.raises(ValidationError):
        element.text = "edited law"
