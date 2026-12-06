"""Load sections and chunks into Postgres (Step 10c, D41, D43).

What: write the 1,103 sections and 1,979 chunks (with their vectors) into
      one database, inside one transaction: all of it lands, or none of it.
Embedding cache (D43): each chunk carries content_hash, a fingerprint of the
      text that was embedded. vectors_by_hash() reads the vectors a database
      already has, so only new or changed chunks are embedded again.
Order inside write() (one transaction, so readers never see a half-load):
  1. new ingest_runs row -> run_id
  2. delete older runs; their chunks go with them (ON DELETE CASCADE)
     (first, because the new chunks reuse the same ids)
  3. sections: insert, or update if the id exists (ON CONFLICT ... DO UPDATE)
  4. chunks: insert, tagged with run_id
  5. delete sections the new load no longer has
"""
import hashlib

import numpy as np
import psycopg

from legal_rag.ingestion.parse_models import Chunk, Section

SECTION_SQL = """
INSERT INTO sections (id, act, number, title, part, chapter_number, chapter_title,
                      subheading, text, cross_refs, start_page, end_page)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (id) DO UPDATE SET
    act = EXCLUDED.act, number = EXCLUDED.number, title = EXCLUDED.title,
    part = EXCLUDED.part, chapter_number = EXCLUDED.chapter_number,
    chapter_title = EXCLUDED.chapter_title, subheading = EXCLUDED.subheading,
    text = EXCLUDED.text, cross_refs = EXCLUDED.cross_refs,
    start_page = EXCLUDED.start_page, end_page = EXCLUDED.end_page
"""

CHUNK_SQL = """
INSERT INTO chunks (id, run_id, kind, act, section_id, refers_to, header, text,
                    embedding, content_hash)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""


def section_id(section: Section) -> str:
    """'BNS-103': the id used everywhere (cross_refs, goldens, citations)."""
    return f"{section.act}-{section.number}"


def content_hash(chunk: Chunk) -> str:
    """Fingerprint of exactly what gets embedded (header + text)."""
    return hashlib.sha256(chunk.embed_text.encode("utf-8")).hexdigest()


def vectors_by_hash(conn: psycopg.Connection, model: str) -> dict[str, np.ndarray]:
    """Vectors this database already holds for `model`, keyed by content_hash.
    Vectors from another model are never reused: they mean something else."""
    rows = conn.execute(
        "SELECT c.content_hash, c.embedding FROM chunks c "
        "JOIN ingest_runs r ON r.id = c.run_id WHERE r.embed_model = %s",
        (model,),
    ).fetchall()
    # newer pgvector returns a Vector object, older a numpy array
    return {h: np.asarray(v.to_numpy() if hasattr(v, "to_numpy") else v, dtype=np.float32)
            for h, v in rows}


def write(conn: psycopg.Connection, sections: list[Section], chunks: list[Chunk],
          vectors: dict[str, np.ndarray], model: str) -> int:
    """Replace the database's content with these sections and chunks.
    `vectors` maps content_hash -> vector for every chunk. Returns run_id."""
    missing = [c.id for c in chunks if content_hash(c) not in vectors]
    if missing:
        raise ValueError(f"{len(missing)} chunks have no vector, e.g. {missing[:3]}")
    dims = len(next(iter(vectors.values())))

    with conn.transaction():                     # all or nothing
        run_id = conn.execute(
            "INSERT INTO ingest_runs (embed_model, dimensions, chunk_count) "
            "VALUES (%s, %s, %s) RETURNING id",
            (model, dims, len(chunks)),
        ).fetchone()[0]
        conn.execute("DELETE FROM ingest_runs WHERE id <> %s", (run_id,))
        with conn.cursor() as cur:
            cur.executemany(SECTION_SQL, [
                (section_id(s), s.act, s.number, s.title, s.part, s.chapter_number,
                 s.chapter_title, s.subheading, s.text, s.cross_refs,
                 s.start_page, s.end_page)
                for s in sections
            ])
            cur.executemany(CHUNK_SQL, [
                (c.id, run_id, c.kind.value, c.act, c.section_id, c.refers_to,
                 c.header, c.text, vectors[content_hash(c)], content_hash(c))
                for c in chunks
            ])
        conn.execute("DELETE FROM sections WHERE id <> ALL(%s)",
                     ([section_id(s) for s in sections],))
    return run_id
