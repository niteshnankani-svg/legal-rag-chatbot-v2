"""Database connections (Step 10c).

What: connect() opens a Postgres connection that understands the pgvector
      `vector` type; database_url() reads the address from .env.
Why: the code is the same for Docker and Supabase; only the address differs
     (LOCAL_DATABASE_URL / SUPABASE_DATABASE_URL in .env, never in git).
"""
import os

import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

TARGETS = {"local": "LOCAL_DATABASE_URL", "supabase": "SUPABASE_DATABASE_URL"}


def database_url(target: str) -> str:
    """The address for 'local' or 'supabase', from .env."""
    load_dotenv()
    url = os.environ.get(TARGETS[target], "")
    if not url.startswith("postgresql://"):
        raise RuntimeError(f"{TARGETS[target]} is missing or wrong in .env")
    return url


def connect(url: str) -> psycopg.Connection:
    """A connection where numpy arrays go in and out as `vector` values."""
    conn = psycopg.connect(url, connect_timeout=15)
    register_vector(conn)
    # HNSW looks at ef_search candidates and returns at most that many rows.
    # The default (40) is below our LIMIT 50, so raise it for every session.
    conn.execute("SET hnsw.ef_search = 100")
    conn.commit()
    return conn
