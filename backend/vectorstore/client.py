"""Singleton do PersistentClient + acesso a coleções.

Coleções são criadas sob demanda com hnsw:space=cosine. O client é
resetado entre testes via reset_client().
"""

import threading

from . import settings

_client = None
_client_path = None
_lock = threading.Lock()


def get_client(path: str | None = None):
    """Retorna o PersistentClient (singleton por path)."""
    global _client, _client_path
    import chromadb

    resolved = path or settings.CHROMA_DB_PATH
    with _lock:
        if _client is None or _client_path != resolved:
            _client = chromadb.PersistentClient(path=resolved)
            _client_path = resolved
    return _client


def reset_client() -> None:
    """Descarta o singleton (uso em testes / troca de CHROMA_DB_PATH).

    Fecha o client anterior via close() para liberar conexões SQLite e
    file handles — sem isso, suítes longas esgotam os FDs do processo
    (no macOS o limite default é 256 → `OSError: Too many open files`).
    """
    global _client, _client_path
    with _lock:
        try:
            if _client is not None:
                _client.close()
        except Exception:
            pass
        _client = None
        _client_path = None


def get_collection(engine: str, dataset: str, create: bool = True):
    """Coleção Chroma p/ (engine, dataset). create=False retorna None se ausente."""
    engine, dataset = settings.normalize(engine, dataset)
    name, _dim = settings.COLLECTIONS[(engine, dataset)]
    client = get_client()
    if create:
        return client.get_or_create_collection(
            name=name, metadata=settings.HNWS_METADATA
        )
    try:
        return client.get_collection(name=name)
    except Exception:
        return None


def drop_collection(engine: str, dataset: str) -> bool:
    """Remove a coleção (uso em re-migração com --force). Retorna se existia."""
    engine, dataset = settings.normalize(engine, dataset)
    name, _dim = settings.COLLECTIONS[(engine, dataset)]
    client = get_client()
    try:
        client.delete_collection(name=name)
        return True
    except Exception:
        return False


def count(engine: str, dataset: str) -> int:
    col = get_collection(engine, dataset, create=False)
    return col.count() if col is not None else 0
