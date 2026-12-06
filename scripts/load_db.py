"""Step 10c: fill the database(s) with sections, chunks and Arctic vectors.

What: builds all sections and chunks from the PDFs (Steps 1-9), embeds only
      the chunks no target database already has a vector for (D43), and writes
      the same data into each target, one transaction per target.
Run:  uv run --group eval python scripts/load_db.py --target local
      uv run --group eval python scripts/load_db.py --target both
Needs: docker compose up -d (local) and SUPABASE_DATABASE_URL in .env.
"""
import argparse
import gc
import time

import numpy as np

from legal_rag.ingestion.build import build_all
from legal_rag.storage.db import connect, database_url
from legal_rag.storage.load import content_hash, vectors_by_hash, write

MODEL = "Snowflake/snowflake-arctic-embed-l-v2.0"     # D39
MAX_TOKENS = 512                                      # longest chunk is 422 (D39)


def embed(texts: list[str]) -> np.ndarray:
    """Arctic document vectors, length 1, batch 8 (8 GB Mac), then free the model."""
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL)
    model.max_seq_length = MAX_TOKENS
    vectors = model.encode_document(texts, batch_size=8, normalize_embeddings=True,
                                    show_progress_bar=True)
    del model
    gc.collect()
    return np.asarray(vectors, dtype=np.float32)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=["local", "supabase", "both"], default="local")
    args = parser.parse_args()
    targets = ["local", "supabase"] if args.target == "both" else [args.target]

    print("Building sections and chunks from the four Acts (about 2 minutes) ...")
    sections, chunks = build_all()
    print(f"{len(sections)} sections, {len(chunks)} chunks")

    # Embedding cache: reuse any vector a target already has for the same text
    known: dict[str, np.ndarray] = {}
    for target in targets:
        with connect(database_url(target)) as conn:
            found = vectors_by_hash(conn, MODEL)
        print(f"{target}: {len(found)} vectors already stored")
        known |= found
    todo = {content_hash(c): c.embed_text for c in chunks if content_hash(c) not in known}
    print(f"embedding {len(todo)} new or changed chunks (reusing {len(chunks) - len(todo)})")
    if todo:
        known |= dict(zip(todo, embed(list(todo.values())), strict=True))

    for target in targets:
        started = time.time()
        with connect(database_url(target)) as conn:
            run_id = write(conn, sections, chunks, known, MODEL)
            counts = conn.execute(
                "SELECT (SELECT count(*) FROM sections), (SELECT count(*) FROM chunks)"
            ).fetchone()
        print(f"{target}: run {run_id}, {counts[0]} sections, {counts[1]} chunks "
              f"({time.time() - started:.0f} s)")


if __name__ == "__main__":
    main()
