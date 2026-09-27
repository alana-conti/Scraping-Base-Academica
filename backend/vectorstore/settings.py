"""Config do ChromaDB persistido em arquivo.

- CHROMA_DB_PATH: pasta do PersistentClient (default: <repo_root>/chroma_db).
  Em Docker, montar volume ./chroma_db:/app/chroma_db e setar CHROMA_DB_PATH=/app/chroma_db.
- CHROMA_ENABLED: "false" desliga o Chroma e volta tudo p/ SQLite (fallback/rollback).
"""

import os

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", os.path.join(_PROJECT_ROOT, "chroma_db"))
CHROMA_ENABLED = os.getenv("CHROMA_ENABLED", "true").strip().lower() not in (
    "0",
    "false",
    "no",
    "off",
)

# (engine, dataset) -> (nome da coleção, dimensão esperada)
# engine: "ai" | "tfidf" — dataset: "completo" | "reduzido" | "pares"
COLLECTIONS = {
    ("ai", "completo"): ("pubs_completo_ia", 3072),
    ("tfidf", "completo"): ("pubs_completo_tfidf", 300),
    ("ai", "reduzido"): ("pubs_reduzido_ia", 3072),
    ("tfidf", "reduzido"): ("pubs_reduzido_tfidf", 300),
    ("tfidf", "pares"): ("pubs_reduzido_tfidf_2gram", 300),
}

# Coluna SQLite legada correspondente (fallback + migração). Removida do
# schema após a migração; o código nunca deve referenciá-la diretamente —
# usar store.resolve_vectors() / store.upsert_vectors().
SQLITE_COLUMNS = {
    ("ai", "completo"): "embeddings_ia",
    ("tfidf", "completo"): "vetorizacao_tf_idf",
    ("ai", "reduzido"): "embeddings_ia",
    ("tfidf", "reduzido"): "vetorizacao_tf_idf",
    ("tfidf", "pares"): "vetorizacao_tf_idf_2gram",
}

# Espaço de distância do HNSW: cosseno, para bater com o sklearn usado antes.
# Similaridade = 1 - distancia.
HNWS_METADATA = {"hnsw:space": "cosine"}

UPSERT_BATCH_SIZE = 1000
FETCH_BATCH_SIZE = 5000


def normalize(engine: str, dataset: str) -> tuple[str, str]:
    engine = (engine or "ai").strip().lower()
    dataset = (dataset or "completo").strip().lower()
    if engine not in ("ai", "tfidf"):
        raise ValueError(f"engine inválido: {engine!r} (use 'ai'|'tfidf')")
    if dataset not in ("completo", "reduzido", "pares"):
        raise ValueError(
            f"dataset inválido: {dataset!r} (use 'completo'|'reduzido'|'pares')"
        )
    if engine == "ai" and dataset == "pares":
        # Pares só existe p/ TF-IDF 2-gram; IA de pares = IA do reduzido.
        dataset = "reduzido"
    return engine, dataset
