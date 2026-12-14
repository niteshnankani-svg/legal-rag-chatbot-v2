# The box for the Legal RAG API (D49). Built on the Mac (ARM), runs on Graviton (ARM).
FROM python:3.11-slim

# uv, copied from its official image (same version as on the Mac)
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/models
WORKDIR /app


# 1) Packages first: only pyproject + lock. This layer is reused on every
#    rebuild until the package list changes, so code edits rebuild in seconds.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# 2) Then our own code
COPY README.md ./
COPY src ./src
RUN chmod -R a+rX /app/src
RUN uv sync --frozen --no-dev

# 3) Run as a normal user, not the administrator (root)
RUN useradd --create-home app && mkdir -p /models && chown app /models
USER app

# 4) Start the API
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
# Behind Caddy: read the real visitor IP from its X-Forwarded-For note (port 8000 is closed to the internet)
CMD ["uvicorn", "legal_rag.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]