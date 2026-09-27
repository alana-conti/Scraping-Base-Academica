"""
QW4 — get_ipg_map opt-in para /publications e /search/semantic

Cobre include_ipg=false default (Biblioteca sem pagar topologia) e o lookup
de IPG no cache topológico persistido (com fallback para o pipeline legado
quando não há run no banco).
Manutenção: se voltar a default true ou mudar nome para with_ipg,
atualizar asserts de IsNone/IsNotNone. Se trocar ai→tfidf no IPG,
atualizar seed para vetores correspondentes.
"""
import unittest
import json
from unittest.mock import patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from backend.database.models import Base, University, PPG, Publication, PublicationEmbedding
from backend.tests.vectorstore.seed import seed_chroma
from backend.main import app, get_db, get_ipg_map
from backend.topology.cache_builder import build_single_run
from backend.utils.cache import invalidate_all, topology_cache


def seed_ipg_db(db):
    uni = University(name="FURB", acronym="FURB", region="SUL")
    db.add(uni)
    db.commit()
    ppg = PPG(nome_programa="PROGRAMA TESTE", sigla="PPGT", nota_capes="5", university_id=uni.id)
    db.add(ppg)
    db.commit()
    pubs = []
    vecs = [[1.0, 0.0, 0.0], [0.9, 0.1, 0.0], [0.8, 0.2, 0.0], [0.0, 1.0, 0.0]]
    chroma_vecs = {}
    for i, vec in enumerate(vecs):
        pub = Publication(
            titulo=f"Pub IPG {i}",
            autor=f"Autor {i}",
            fonte_url=f"http://test.com/ipg/{i}",
            ppg_id=ppg.id,
            ano=2020,
            tipo_documento="Tese",
        )
        db.add(pub)
        db.flush()
        emb = PublicationEmbedding(
            publication_id=pub.id,
            texto_concatenado="texto teste",
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_embeddings_ia=json.dumps([0.1, 0.2, 0.3]),
            similaridade_cos_tf_idf="0.9",
            similaridade_cos_embeddings_ia="0.95",
        )
        db.add(emb)
        chroma_vecs[pub.id] = vec
        pubs.append(pub)
    db.commit()
    # Vetores densos vivem no Chroma (fora do SQLite).
    seed_chroma("ai", "completo", chroma_vecs)
    seed_chroma("tfidf", "completo", chroma_vecs)
    return pubs


class TestIPGOptIn(unittest.TestCase):
    """Garante que Biblioteca não paga topologia sem opt-in e que IPG usa lookup persistido."""

    def setUp(self):
        invalidate_all()
        topology_cache.clear()
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        self.pubs = seed_ipg_db(self.db)

        def override_get_db():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_publications_without_ipg_ipg_null_and_no_topology_cost(self):
        """Sem ?include_ipg (default false) não deve chamar get_ipg_map e ipg=null."""
        with patch("backend.main.get_ipg_map") as mock_ipg:
            mock_ipg.return_value = {999: 0.9}
            r = self.client.get("/publications/?limit=5")
            self.assertEqual(r.status_code, 200)
            mock_ipg.assert_not_called()
            for item in r.json()["data"]:
                self.assertIsNone(item["ipg"])

    def test_publications_with_include_ipg_returns_float(self):
        """?include_ipg=true deve retornar ipg float em [-1,1] (pipeline legado, sem run)."""
        r = self.client.get("/publications/?limit=5&include_ipg=true")
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(len(data), 4)
        for item in data:
            self.assertIsNotNone(item["ipg"])
            self.assertIsInstance(item["ipg"], float)
            self.assertGreaterEqual(item["ipg"], -1.0)
            self.assertLessEqual(item["ipg"], 1.0)

    def test_publications_ipg_stable_across_calls(self):
        """Chamadas repetidas com include_ipg=true devem dar o mesmo ipg."""
        r1 = self.client.get("/publications/?limit=2&include_ipg=true")
        self.assertEqual(r1.status_code, 200)
        ipg_first = [p["ipg"] for p in r1.json()["data"]]
        r2 = self.client.get("/publications/?limit=2&include_ipg=true")
        ipg_second = [p["ipg"] for p in r2.json()["data"]]
        self.assertEqual(ipg_first, ipg_second)

    def test_publications_default_without_param_is_opt_out(self):
        """Chamada legada sem ?include_ipg deve se comportar como false (ipg null) — compat."""
        r = self.client.get("/publications/?limit=2")
        for item in r.json()["data"]:
            self.assertIsNone(item["ipg"])

    def test_semantic_without_ipg(self):
        """Busca semântica sem include_ipg deve ter ipg null (mock AI para evitar OPENAI_API_KEY)."""
        with patch("backend.utils.ai_handler.AIHandler") as MockAI:
            mock_inst = MagicMock()
            mock_inst.get_embedding.return_value = [1.0, 0.0, 0.0]
            MockAI.return_value = mock_inst
            r = self.client.get("/search/semantic?query=teste&limit=5")
            self.assertEqual(r.status_code, 200)
            for item in r.json()["data"]:
                self.assertIsNone(item.get("ipg"))

    def test_semantic_with_ipg(self):
        """Semântica com include_ipg=true deve retornar ipg quando há resultados; false volta a null."""
        with patch("backend.utils.ai_handler.AIHandler") as MockAI:
            mock_inst = MagicMock()
            mock_inst.get_embedding.return_value = [1.0, 0.0, 0.0]
            MockAI.return_value = mock_inst
            r = self.client.get("/search/semantic?query=teste&limit=5&include_ipg=true")
            self.assertEqual(r.status_code, 200)
            if r.json()["data"]:
                for item in r.json()["data"]:
                    self.assertIsNotNone(item.get("ipg"))
            r2 = self.client.get("/search/semantic?query=teste&limit=5&include_ipg=false")
            for item in r2.json()["data"]:
                self.assertIsNone(item.get("ipg"))

    def test_lookup_uses_persisted_run(self):
        """Com run persistido, get_ipg_map deve servir os mesmos valores via lookup."""
        db = self.Session()
        try:
            before = get_ipg_map(db)
            self.assertGreater(len(before), 0)
            res = build_single_run(db, engine="ai", dataset="completo")
            self.assertEqual(res["status"], "built")
            ids = [p.id for p in self.pubs]
            after = get_ipg_map(db, ids)
            self.assertEqual(set(after.keys()), set(ids))
            for pid, ipg in after.items():
                self.assertAlmostEqual(ipg, before[pid], places=5)
        finally:
            db.close()

    def test_get_ipg_map_publication_ids_filter(self):
        """get_ipg_map com ids deve retornar só os ids pedidos."""
        db = self.Session()
        try:
            wanted = [self.pubs[0].id, self.pubs[2].id]
            m = get_ipg_map(db, wanted)
            self.assertEqual(set(m.keys()), set(wanted))
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
