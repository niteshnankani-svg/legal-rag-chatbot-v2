import numpy as np
import pytest

from legal_rag.ingestion.parse_models import Chunk, ChunkKind, Section
from legal_rag.storage.load import content_hash, section_id, write


def chunk(text: str) -> Chunk:
    return Chunk(id="DPDP-1-1", kind=ChunkKind.SECTION, ordinal=1, act="DPDP",
                 section_id="DPDP-1", start_page=1, end_page=1, header="DPDP > Section 1", text=text)


def test_hash_changes_only_when_the_embedded_text_changes():
    assert content_hash(chunk("same words")) == content_hash(chunk("same words"))
    assert content_hash(chunk("same words")) != content_hash(chunk("other words"))


def test_section_id_matches_cross_ref_format():
    s = Section(act="BNS", number="4A", title="t", text="x", start_page=1, end_page=1,
                chapter_number="I", chapter_title="P")
    assert section_id(s) == "BNS-4A"


def test_write_refuses_chunks_without_a_vector():
    with pytest.raises(ValueError, match="1 chunks have no vector"):
        write(None, [], [chunk("x")], {"other-hash": np.zeros(1024)}, "model")
