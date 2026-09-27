"""Isolamento do ChromaDB nos testes.

Todos os testes usam um chroma_db temporário por sessão (vazio), de modo
que o código exercise o fallback SQLite — igual ao comportamento pré-Chroma.
Testes do próprio vectorstore criam seus vetores nesse diretório isolado.
"""

import pytest


@pytest.fixture(scope="session", autouse=True)
def _isolated_chroma(tmp_path_factory):
    from backend.vectorstore import client, settings

    tmp = str(tmp_path_factory.mktemp("chroma_test"))
    prev_path = settings.CHROMA_DB_PATH
    settings.CHROMA_DB_PATH = tmp
    client.reset_client()
    yield
    client.reset_client()
    settings.CHROMA_DB_PATH = prev_path


@pytest.fixture(autouse=True)
def _clean_chroma_each_test():
    """Coleções vazias a cada teste — sem contaminação entre seeds."""
    from backend.tests.vectorstore.seed import clear_chroma

    clear_chroma()
    yield
    clear_chroma()
