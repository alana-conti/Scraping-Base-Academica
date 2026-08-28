import unittest
import json
from unittest.mock import patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from backend.database.models import Base, University, PPG, Publication, PublicationEmbedding
from backend.main import app, get_db, get_ipg_map, invalidate_ipg_cache, _IPG_CACHE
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
            embeddings_ia=json.dumps(vec),
            vetorizacao_tf_idf=json.dumps(vec),
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_embeddings_ia=json.dumps([0.1, 0.2, 0.3]),
            similaridade_cos_tf_idf="0.9",
            similaridade_cos_embeddings_ia="0.95",
        )
        db.add(emb)
        pubs.append(pub)
    db.commit()
    return pubs


class TestIPGOptIn(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        invalidate_ipg_cache()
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
        invalidate_ipg_cache()

    def test_publications_without_ipg_ipg_null_and_no_topology_cost(self):
        # Sem include_ipg, deve retornar rápido e ipg null, e não popular topology_cache via get_ipg_map?
        # Na prática, get_ipg_map não deve ser chamado
        with patch("backend.main.get_ipg_map") as mock_ipg:
            mock_ipg.return_value = {999: 0.9}
            r = self.client.get("/publications/?limit=5")
            self.assertEqual(r.status_code, 200)
            # deve ter chamado get_ipg_map? Não, pois include_ipg=false default
            mock_ipg.assert_not_called()
            for item in r.json()["data"]:
                self.assertIsNone(item["ipg"])

    def test_publications_with_include_ipg_returns_float(self):
        r = self.client.get("/publications/?limit=5&include_ipg=true")
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(len(data), 4)
        for item in data:
            self.assertIsNotNone(item["ipg"])
            self.assertIsInstance(item["ipg"], float)
            self.assertGreaterEqual(item["ipg"], -1.0)
            self.assertLessEqual(item["ipg"], 1.0)
        # segunda chamada com include_ipg true deve ser HIT (topology cache)
        r2 = self.client.get("/publications/?limit=5&include_ipg=true")
        self.assertEqual(r2.status_code, 200)
        # topology_cache deve ter entrada get_topology_data
        self.assertGreater(len(topology_cache), 0)

    def test_publications_ipg_cache_hit_second_call(self):
        r1 = self.client.get("/publications/?limit=2&include_ipg=true")
        self.assertEqual(r1.status_code, 200)
        ipg_first = [p["ipg"] for p in r1.json()["data"]]
        r2 = self.client.get("/publications/?limit=2&include_ipg=true")
        ipg_second = [p["ipg"] for p in r2.json()["data"]]
        self.assertEqual(ipg_first, ipg_second)

    def test_publications_default_without_param_is_opt_out(self):
        # chamada legada sem ?include_ipg deve se comportar como false
        r = self.client.get("/publications/?limit=2")
        for item in r.json()["data"]:
            self.assertIsNone(item["ipg"])

    def test_semantic_without_ipg(self):
        # semantic sem include_ipg deve ter ipg null
        with patch("backend.utils.ai_handler.AIHandler") as MockAI:
            mock_inst = MagicMock()
            mock_inst.get_embedding.return_value = [1.0, 0.0, 0.0]
            MockAI.return_value = mock_inst
            r = self.client.get("/search/semantic?query=teste&limit=5")
            self.assertEqual(r.status_code, 200)
            for item in r.json()["data"]:
                self.assertIsNone(item.get("ipg"))

    def test_semantic_with_ipg(self):
        with patch("backend.utils.ai_handler.AIHandler") as MockAI:
            mock_inst = MagicMock()
            mock_inst.get_embedding.return_value = [1.0, 0.0, 0.0]
            MockAI.return_value = mock_inst
            r = self.client.get("/search/semantic?query=teste&limit=5&include_ipg=true")
            self.assertEqual(r.status_code, 200)
            # deve ter ipg quando relevante
            if r.json()["data"]:
                for item in r.json()["data"]:
                    self.assertIsNotNone(item.get("ipg"))
            # segunda chamada com include_ipg=false deve voltar a null
            r2 = self.client.get("/search/semantic?query=teste&limit=5&include_ipg=false")
            for item in r2.json()["data"]:
                self.assertIsNone(item.get("ipg"))

    def test_invalidate_ipg_cache_clears(self):
        # preenche
        r = self.client.get("/publications/?limit=2&include_ipg=true")
        self.assertIsNotNone(r.json()["data"][0]["ipg"])
        from backend.main import _IPG_CACHE as cache_before
        self.assertGreater(len(cache_before), 0)
        invalidate_ipg_cache()
        from backend.main import _IPG_CACHE as cache_after
        self.assertEqual(len(cache_after), 0)
        # também via admin endpoint requer auth, mas testar função direta
        # após invalidar, prox call repopula
        r2 = self.client.get("/publications/?limit=2&include_ipg=true")
        self.assertIsNotNone(r2.json()["data"][0]["ipg"])

    def test_get_ipg_map_force_refresh(self):
        db = self.Session()
        try:
            # first call populates
            m1 = get_ipg_map(db)
            self.assertGreater(len(m1), 0)
            # second call sem force deve retornar mesmo objeto (cache)
            m2 = get_ipg_map(db)
            self.assertEqual(m1, m2)
            # force_refresh deve recomputar (mesmo resultado mas novo timestamp)
            m3 = get_ipg_map(db, force_refresh=True)
            self.assertEqual(m1, m3)
        finally:
            db.close()

    def test_topology_cache_used_by_ipg(self):
        # get_ipg_map deve usar topology_service.get_topology_data que é cacheado
        from backend.topology.service import get_topology_data
        db = self.Session()
        try:
            topology_cache.clear()
            get_ipg_map(db, force_refresh=True)
            size_after = len(topology_cache)
            self.assertGreater(size_after, 0)
            # segunda chamada sem force não deve aumentar cache
            get_ipg_map(db)
            self.assertEqual(len(topology_cache), size_after)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
