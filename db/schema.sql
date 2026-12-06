-- Legal RAG v2: database tables (Step 10b, D41; content_hash Step 10c, D43).
-- Safe to run more than once: every statement uses IF NOT EXISTS.
-- Local:    docker exec -i legal-rag-db psql -U legal -d legal_rag < db/schema.sql
-- Supabase: paste into the SQL Editor and click Run (choose "Run and enable RLS").

CREATE EXTENSION IF NOT EXISTS vector;

-- One row per load, so vectors from different models never mix
CREATE TABLE IF NOT EXISTS ingest_runs (
    id            serial PRIMARY KEY,
    embed_model   text NOT NULL,          -- 'Snowflake/snowflake-arctic-embed-l-v2.0'
    dimensions    int  NOT NULL,          -- 1024
    chunk_count   int,
    started_at    timestamptz NOT NULL DEFAULT now()
);

-- One row per section: what the answer step reads in full
CREATE TABLE IF NOT EXISTS sections (
    id             text PRIMARY KEY,      -- 'BNS-103'
    act            text NOT NULL CHECK (act IN ('BNS', 'BNSS', 'BSA', 'DPDP')),
    number         text NOT NULL,         -- '103', '4A'
    title          text NOT NULL,
    part           text,
    chapter_number text,
    chapter_title  text,
    subheading     text,
    text           text NOT NULL,
    cross_refs     text[] NOT NULL DEFAULT '{}',   -- Step 9 links: {'BNS-122'}
    start_page     int,
    end_page       int,
    UNIQUE (act, number)
);

-- One row per chunk: what search looks through
CREATE TABLE IF NOT EXISTS chunks (
    id           text PRIMARY KEY,
    run_id       int  NOT NULL REFERENCES ingest_runs (id) ON DELETE CASCADE,
    kind         text NOT NULL,           -- section piece or schedule table row
    act          text NOT NULL,
    section_id   text REFERENCES sections (id),   -- empty for schedule table rows
    refers_to    text[] NOT NULL DEFAULT '{}',    -- sections a table row describes
    header       text NOT NULL,           -- 'BNS > Chapter VI > Section 103 Murder'
    text         text NOT NULL,
    embedding    vector(1024) NOT NULL,   -- Arctic's 1,024 numbers
    search_words tsvector GENERATED ALWAYS AS
                 (to_tsvector('english', header || ' ' || text)) STORED   -- keyword half
);
-- Embedding cache (D43): fingerprint of the text that was embedded. Added with
-- ALTER so databases created before Step 10c get it too.
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS content_hash text NOT NULL;

-- Keyword search: GIN index over the words. Vector search: no index yet
-- (1,979 rows: exact comparison takes milliseconds; HNSW only past ~50,000).
CREATE INDEX IF NOT EXISTS chunks_search_words ON chunks USING gin (search_words);
CREATE INDEX IF NOT EXISTS chunks_act ON chunks (act);
CREATE INDEX IF NOT EXISTS chunks_content_hash ON chunks (content_hash);



-- HNSW vector index (D45): Supabase free tier took 712 ms to scan all 1,979
-- vectors; the index checks only near neighbours. Search sets ef_search = 100.
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw
    ON chunks USING hnsw (embedding vector_cosine_ops);
-- ---------------------------------------------------------------------------
-- Step 11-12: conversations (short-term memory, D42), logs, caches (D43)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS conversations (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at      timestamptz NOT NULL DEFAULT now(),
    last_active_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS messages (
    id               bigserial PRIMARY KEY,
    conversation_id  uuid NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    role             text NOT NULL CHECK (role IN ('user', 'assistant')),
    content          text NOT NULL,
    cited_sections   text[] NOT NULL DEFAULT '{}',
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS messages_conversation ON messages (conversation_id, id);

-- One row per question: what happened, how long, how much (kept 90 days, D42)
CREATE TABLE IF NOT EXISTS query_logs (
    id               bigserial PRIMARY KEY,
    conversation_id  uuid REFERENCES conversations (id) ON DELETE SET NULL,
    question         text NOT NULL,         -- phone / Aadhaar numbers masked
    plan             jsonb,                 -- Claude's SearchPlan, NULL = fallback path
    section_ids      text[] NOT NULL DEFAULT '{}',
    linked_ids       text[] NOT NULL DEFAULT '{}',
    cited_ids        text[] NOT NULL DEFAULT '{}',
    invalid_cites    text[] NOT NULL DEFAULT '{}',
    cache            text,                  -- 'answer', 'search' or NULL
    timings_ms       jsonb NOT NULL DEFAULT '{}',
    input_tokens     int,
    output_tokens    int,
    error            text,
    feedback         smallint,              -- +1 / -1 from the user, later
    created_at       timestamptz NOT NULL DEFAULT now()
);

-- Caches: exact match on the normalised first question only (D43)
CREATE TABLE IF NOT EXISTS rewrite_cache (
    question_key  text PRIMARY KEY,
    plan          jsonb NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS search_cache (
    question_key  text NOT NULL,
    run_id        int  NOT NULL REFERENCES ingest_runs (id) ON DELETE CASCADE,
    section_ids   text[] NOT NULL,
    scores        real[] NOT NULL,
    linked_ids    text[] NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (question_key, run_id)
);

CREATE TABLE IF NOT EXISTS answer_cache (
    question_key  text NOT NULL,
    run_id        int  NOT NULL REFERENCES ingest_runs (id) ON DELETE CASCADE,
    answer        text NOT NULL,
    cited_ids     text[] NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (question_key, run_id)
);

-- Guardrail 4 data: the best reranker score per question, to set the
-- "not found" threshold from real numbers
ALTER TABLE query_logs ADD COLUMN IF NOT EXISTS top_score real;
