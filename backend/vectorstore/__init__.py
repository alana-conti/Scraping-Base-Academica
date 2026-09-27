"""Vectorstore ChromaDB — embeddings fora do SQLite.

Uso típico (dual-read, Chroma primeiro com fallback p/ SQLite):

    from backend.vectorstore import store

    vec_map = store.resolve_vectors(db, dataset="completo", engine="ai")
    # {publication_id: [float, ...]}

Escrita dupla (coletas/scripts):

    store.upsert_vectors("ai", "completo", {pub_id: vetor}, {pub_id: doc}, {pub_id: meta})
"""

from . import settings, client, store

__all__ = ["settings", "client", "store"]
