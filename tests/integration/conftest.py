"""Shared fixture: the real sections and chunks, loaded once into a TEST database
with stand-in vectors (no model needed). Needs TEST_DATABASE_URL, e.g.
postgresql://legal:legal@localhost:5432/legal_rag_test"""
import os
from pathlib import Path

import numpy as np
import psycopg
import pytest

from legal_rag.ingestion.build import PDFS, build_all
from legal_rag.storage.db import connect
from legal_rag.storage.load import content_hash, write

URL = os.environ.get("TEST_DATABASE_URL")
SCHEMA = Path("db/schema.sql")


@pytest.fixture(scope="session")
def loaded():
    if not URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    if not all(p.exists() for p in PDFS.values()):
        pytest.skip("Act PDFs are not stored in git")
    sections, chunks = build_all()
    rng = np.random.default_rng(0)
    vectors = {content_hash(c): v / np.linalg.norm(v)
               for c, v in zip(chunks, rng.normal(size=(len(chunks), 1024)), strict=True)}
    with psycopg.connect(URL, autocommit=True) as plain:     # the vector type must exist
        plain.execute(SCHEMA.read_text())                    # before connect() registers it
    with connect(URL) as conn:
        write(conn, sections, chunks, vectors, "test-model")
        yield conn, sections, chunks, vectors
