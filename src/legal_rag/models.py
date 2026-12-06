"""Load the two local models once (D39, D46), shared by the API and the eval.

float16 halves memory on a Mac GPU (MPS) or an NVIDIA GPU; on a plain CPU
float16 is slow, so float32 is used there. A lock lets several API requests
share one model safely: on an 8 GB machine we cannot afford one copy per request.
"""
import threading
from typing import Any

EMBED_MODEL = "Snowflake/snowflake-arctic-embed-l-v2.0"
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
MAX_TOKENS = 512


class Locked:
    """Lets only one thread at a time use the wrapped model."""

    def __init__(self, model: Any) -> None:
        self.model = model
        self.lock = threading.Lock()

    def encode_query(self, texts: list[str]) -> Any:
        with self.lock:
            return self.model.encode_query(texts, normalize_embeddings=True)

    def predict(self, pairs: list[tuple[str, str]]) -> Any:
        with self.lock:
            return self.model.predict(pairs)


def load_models() -> tuple[Locked, Locked]:
    """(embedder, reranker), each wrapped in a lock."""
    import torch
    from sentence_transformers import CrossEncoder, SentenceTransformer

    gpu = torch.backends.mps.is_available() or torch.cuda.is_available()
    kwargs = {"dtype": "float16"} if gpu else {}
    embedder = SentenceTransformer(EMBED_MODEL, model_kwargs=kwargs)
    embedder.max_seq_length = MAX_TOKENS
    reranker = CrossEncoder(RERANK_MODEL, max_length=MAX_TOKENS, model_kwargs=kwargs)
    return Locked(embedder), Locked(reranker)
