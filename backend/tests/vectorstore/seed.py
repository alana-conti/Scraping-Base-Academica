"""Seed de vetores no Chroma isolado para testes.

Escreve direto na coleção (sem checagem de dimensão — testes usam vetores
pequenos, ex. 8 dims). O conftest limpa todas as coleções antes de cada
teste, então não há contaminação entre testes.
"""

import os
import tempfile

from backend.vectorstore import settings as _settings
from backend.vectorstore.client import get_collection
from backend.vectorstore.store import chroma_id

_TEST_DIR = None


def _ensure_test_chroma() -> None:
    """Redireciona p/ dir temporário se ainda apontar p/ o chroma_db real.

    Sob pytest o conftest já isolou (no-op). Em execução direta
    (`python backend/tests/...`), evita corromper o chroma_db de produção.
    """
    global _TEST_DIR
    from backend.vectorstore import client as _client

    prod = os.path.abspath(
        os.path.join(
            os.path.dirname(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            ),
            "..",
            "chroma_db",
        )
    )
    if os.path.abspath(_settings.CHROMA_DB_PATH) == prod and _TEST_DIR is None:
        _TEST_DIR = tempfile.mkdtemp(prefix="chroma_unit_")
        _settings.CHROMA_DB_PATH = _TEST_DIR
        _client.reset_client()


def seed_chroma(engine: str, dataset: str, vectors: dict) -> int:
    """vectors: {publication_id: [float, ...]}. Retorna nº de vetores."""
    _ensure_test_chroma()
    if not vectors:
        return 0
    col = get_collection(engine, dataset, create=True)
    ids = [chroma_id(pid) for pid in vectors]
    embs = [[float(x) for x in v] for v in vectors.values()]
    col.upsert(ids=ids, embeddings=embs)
    return len(ids)


def clear_chroma() -> None:
    """Apaga todas as coleções (uso no conftest, antes de cada teste)."""
    from backend.vectorstore import settings
    from backend.vectorstore.client import get_client

    client = get_client()
    for (_engine, _dataset), (name, _dim) in settings.COLLECTIONS.items():
        try:
            client.delete_collection(name=name)
        except Exception:
            pass
