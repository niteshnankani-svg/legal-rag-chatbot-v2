"""Loads real sections and chunks into a TEST database (never the real one).
Needs TEST_DATABASE_URL, e.g. postgresql://legal:legal@localhost:5432/legal_rag_test"""
import os
from pathlib import Path

import numpy as np
import psycopg
import pytest

from legal_rag.ingestion.build import PDFS, build_all
from legal_rag.storage.db import connect
from legal_rag.storage.load import content_hash, vectors_by_hash, write

URL = os.environ.get("TEST_DATABASE_URL")
SCHEMA = Path("db/schema.sql")


@pytest.fixture(scope="module")
def loaded():
    if not URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    if not all(p.exists() for p in PDFS.values()):
        pytest.skip("Act PDFs are not stored in git")
    sections, chunks = build_all()
    # stand-in vectors: no model needed
    rng = np.random.default_rng(0)
    vectors = {content_hash(c): v / np.linalg.norm(v)
               for c, v in zip(chunks, rng.normal(size=(len(chunks), 1024)), strict=True)}
    with psycopg.connect(URL, autocommit=True) as plain:   # the vector type must exist
        # before connect() registers it
        plain.execute(SCHEMA.read_text())
    with connect(URL) as conn:
        write(conn, sections, chunks, vectors, "test-model")
        yield conn, sections, chunks, vectors


def test_everything_is_loaded_once(loaded):
    conn, sections, chunks, _ = loaded
    assert conn.execute(
        "SELECT count(*) FROM sections").fetchone()[0] == len(sections)
    assert conn.execute(
        "SELECT count(*) FROM chunks").fetchone()[0] == len(chunks)


def test_every_cross_ref_points_to_a_stored_section(loaded):
    conn = loaded[0]
    dangling = conn.execute("SELECT count(*) FROM sections s, unnest(s.cross_refs) r "
                            "WHERE r NOT IN (SELECT id FROM sections)").fetchone()[0]
    assert dangling == 0


def test_reload_reuses_every_vector_and_keeps_one_run(loaded):
    conn, sections, chunks, vectors = loaded
    known = vectors_by_hash(conn, "test-model")
    assert set(known) == set(vectors)
    write(conn, sections, chunks, known, "test-model")
    assert conn.execute("SELECT count(*) FROM ingest_runs").fetchone()[0] == 1


def test_a_chunk_finds_itself_by_cosine_distance(loaded):
    conn, _, chunks, vectors = loaded
    target = chunks[100]
    found = conn.execute("SELECT id FROM chunks ORDER BY embedding <=> %s LIMIT 1",
                         (vectors[content_hash(target)],)).fetchone()[0]
    assert found == target.id


def test_keyword_search_finds_snatching(loaded):
    from legal_rag.retrieval.search import keyword_search
    hits = keyword_search(loaded[0], "my gold chain was snatched on the road")
    assert "BNS-304" in {h.section_id for h in hits[:5]}


def test_hybrid_search_puts_a_chunk_first_for_its_own_vector_and_words(loaded):
    from legal_rag.retrieval.search import hybrid_search
    conn, _, chunks, vectors = loaded
    target = chunks[100]
    hits = hybrid_search(conn, [vectors[content_hash(target)]], [target.text])
    assert hits[0].chunk_id == target.id
