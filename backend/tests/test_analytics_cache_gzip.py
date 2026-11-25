import unittest
import json
import time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from backend.database.models import Base, University, PPG, Publication, PublicationEmbedding, PublicationEmbeddingReduzido
from backend.main import app, get_db
from backend.tests.vectorstore.seed import seed_chroma
from backend.utils.cache import invalidate_all, topology_cache, analytics_cache, cache_stats
from backend.database import crud


def seed_analytics_db(db):
    # Universidades e PPGs
    uni1 = University(name="UNIVERSIDADE A", acronym="UNIA", region="SUL")
    uni2 = University(name="UNIVERSIDADE B", acronym="UNIB", region="SUDESTE")
    db.add_all([uni1, uni2])
    db.commit()
    ppg1 = PPG(nome_programa="PPG A", sigla="PPGA", nota_capes="5", university_id=uni1.id, ano_criacao=2000)
    ppg2 = PPG(nome_programa="PPG B", sigla="PPGB", nota_capes="6", university_id=uni2.id, ano_criacao=2005)
    ppg3 = PPG(nome_programa="PPG C", sigla="PPGC", nota_capes="7", university_id=uni1.id, ano_criacao=2010)
    db.add_all([ppg1, ppg2, ppg3])
    db.commit()
    pubs = []
    keywords_list = [
        "machine learning; deep learning; ia",
        "redes neurais; deep learning",
        "machine learning; visão computacional",
        "processamento linguagem natural; ia",
        "visão computacional; redes neurais",
    ]
    vectors = [
        [1.0, 0.0, 0.0],
        [0.9, 0.1, 0.0],
        [0.8, 0.2, 0.0],
        [0.0, 1.0, 0.0],
        [0.1, 0.9, 0.0],
    ]
    for i in range(5):
        ppg = [ppg1, ppg1, ppg2, ppg2, ppg3][i]
        pub = Publication(
            titulo=f"Tese {i}",
            autor=f"Autor {i}",
            fonte_url=f"http://test.com/{i}",
            ppg_id=ppg.id,
            ano=2020 + i,
            tipo_documento="tese" if i % 2 == 0 else "dissertacao",
            palavras_chave=keywords_list[i],
        )
        db.add(pub)
        pubs.append((pub, vectors[i]))
    db.commit()
    chroma_vecs = {}
    for pub, vec in pubs:
        emb = PublicationEmbedding(
            publication_id=pub.id,
            texto_concatenado="texto teste para vetorização e coordenadas",
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_embeddings_ia=json.dumps([0.1, 0.2, 0.3]),
            similaridade_cos_tf_idf="0.9",
            similaridade_cos_embeddings_ia="0.95",
        )
        db.add(emb)
        # também popula reduzido para dataset pares/reduzido
        emb_r = PublicationEmbeddingReduzido(
            publication_id=pub.id,
            texto_concatenado="texto teste",
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_tf_idf_2gram=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_embeddings_ia=json.dumps([0.1, 0.2, 0.3]),
            similaridade_cos_tf_idf="0.9",
            similaridade_cos_tf_idf_2gram="0.8",
            similaridade_cos_embeddings_ia="0.95",
        )
        db.add(emb_r)
        chroma_vecs[pub.id] = vec
    db.commit()
    # Vetores densos vivem no Chroma (fora do SQLite).
    seed_chroma("ai", "completo", chroma_vecs)
    seed_chroma("tfidf", "completo", chroma_vecs)
    seed_chroma("ai", "reduzido", chroma_vecs)
    seed_chroma("tfidf", "reduzido", chroma_vecs)
    seed_chroma("tfidf", "pares", chroma_vecs)
    return {"uni1": uni1, "ppg1": ppg1}


class TestThematicDataCache(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_analytics_db(self.db)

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

    def test_thematic_data_hit_after_miss(self):
        r1 = self.client.get("/analytics/thematic-data?dataset=completo")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.headers.get("x-cache"), "MISS")
        self.assertEqual(len(r1.json()), 5)
        r2 = self.client.get("/analytics/thematic-data?dataset=completo")
        self.assertEqual(r2.headers.get("x-cache"), "HIT")
        self.assertEqual(r1.json(), r2.json())

    def test_tematica_warm_matches_request_keys(self):
        """Pré-aquecimento usa a mesma chave que a aba Temática pede → primeira request já é HIT."""
        from backend import main

        main._warm_tematica_defaults(self.db)
        r = self.client.get("/analytics/thematic-data?dataset=completo")
        self.assertEqual(r.headers.get("x-cache"), "HIT")
        self.assertEqual(len(r.json()), 5)
        for engine in ("ai", "tfidf"):
            for ep in ("intra-cluster", "inter-cluster"):
                r = self.client.get(f"/analytics/metrics/{ep}?engine={engine}&dataset=completo&group_by=ppg")
                self.assertEqual(r.headers.get("x-cache"), "HIT", f"{ep} {engine}")

    def test_clusters_k_distinct_keys(self):
        r1 = self.client.get("/analytics/clusters?k=2&engine=ai&dataset=completo")
        self.assertEqual(r1.headers.get("x-cache"), "MISS")
        r2 = self.client.get("/analytics/clusters?k=3&engine=ai&dataset=completo")
        self.assertEqual(r2.headers.get("x-cache"), "MISS")
        self.assertNotEqual(r1.json(), r2.json())
        r3 = self.client.get("/analytics/clusters?k=2&engine=ai&dataset=completo")
        self.assertEqual(r3.headers.get("x-cache"), "HIT")

    def test_intra_cluster_group_by_distinct(self):
        r_ppg = self.client.get("/analytics/metrics/intra-cluster?engine=ai&dataset=completo&group_by=ppg")
        r_reg = self.client.get("/analytics/metrics/intra-cluster?engine=ai&dataset=completo&group_by=regiao")
        r_nota = self.client.get("/analytics/metrics/intra-cluster?engine=ai&dataset=completo&group_by=nota")
        self.assertEqual(r_ppg.headers.get("x-cache"), "MISS")
        self.assertEqual(r_reg.headers.get("x-cache"), "MISS")
        self.assertNotEqual(r_ppg.json(), r_reg.json())
        # hit após miss para mesmo group_by
        r_ppg2 = self.client.get("/analytics/metrics/intra-cluster?engine=ai&dataset=completo&group_by=ppg")
        self.assertEqual(r_ppg2.headers.get("x-cache"), "HIT")

    def test_inter_cluster_hit(self):
        r1 = self.client.get("/analytics/metrics/inter-cluster?engine=ai&dataset=completo&group_by=ppg")
        self.assertEqual(r1.headers.get("x-cache"), "MISS")
        r2 = self.client.get("/analytics/metrics/inter-cluster?engine=ai&dataset=completo&group_by=ppg")
        self.assertEqual(r2.headers.get("x-cache"), "HIT")


class TestAnalyticsCrudCache(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_analytics_db(self.db)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_ppg_types_hit(self):
        # crud.get_analytics_ppg_types é @analytics_cached — segunda chamada deve usar cache
        r1 = crud.get_analytics_ppg_types(self.db)
        self.assertGreater(len(r1), 0)
        size1 = len(analytics_cache)
        r2 = crud.get_analytics_ppg_types(self.db)
        size2 = len(analytics_cache)
        self.assertEqual(r1, r2)
        self.assertEqual(size1, size2)  # não cresceu

    def test_keywords_limit_distinct_keys(self):
        r5 = crud.get_analytics_keywords(self.db, limit=5)
        r10 = crud.get_analytics_keywords(self.db, limit=10)
        # chaves distintas para limits diferentes
        self.assertNotEqual(len(analytics_cache), 0)
        # verificar que ambos estão cacheados separadamente
        stats = cache_stats()
        self.assertGreaterEqual(stats["analytics"]["currsize"], 2)

    def test_keywords_by_ppg_hit(self):
        r1 = crud.get_analytics_keywords_by_ppg(self.db)
        r2 = crud.get_analytics_keywords_by_ppg(self.db)
        self.assertEqual(r1, r2)

    def test_invalidate_on_collect(self):
        crud.get_analytics_ppg_types(self.db)
        crud.get_analytics_keywords(self.db, limit=5)
        self.assertGreater(len(analytics_cache), 0)
        # simula admin batch collect que chama invalidate_all
        invalidate_all()
        self.assertEqual(len(analytics_cache), 0)
        self.assertEqual(len(topology_cache), 0)

    def test_topology_and_analytics_independent(self):
        # topology e analytics usam caches separados
        from backend.topology.service import get_topology_data
        topo = get_topology_data(self.db, engine="ai", dataset="completo", k=2)
        self.assertGreater(len(topology_cache), 0)
        crud.get_analytics_ppg_types(self.db)
        self.assertGreater(len(analytics_cache), 0)
        # invalidar só topology não deve limpar analytics
        from backend.utils.cache import invalidate_topology
        invalidate_topology()
        self.assertEqual(len(topology_cache), 0)
        self.assertGreater(len(analytics_cache), 0)


class TestGZipMiddleware(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_analytics_db(self.db)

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

    def test_large_payload_gzipped(self):
        # thematic-data com 5 docs ~ >1000 bytes deve vir gz quando Accept-Encoding: gzip
        r = self.client.get("/analytics/thematic-data?dataset=completo", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r.status_code, 200)
        # payload 5*~400 bytes >1000, middleware deve comprimir
        self.assertEqual(r.headers.get("content-encoding"), "gzip")
        self.assertGreater(len(r.json()), 0)

    def test_topology_full_gzipped(self):
        r = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=true", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r.headers.get("content-encoding"), "gzip")

    def test_small_payload_not_gzipped(self):
        # root é pequeno (<1000) — não deve comprimir mesmo com Accept-Encoding gzip
        r = self.client.get("/", headers={"Accept-Encoding": "gzip"})
        # GZipMiddleware minimum_size=1000 → não deve ter content-encoding para payload pequeno
        self.assertNotEqual(r.headers.get("content-encoding"), "gzip")
        self.assertEqual(r.status_code, 200)

    def test_gzip_preserves_x_cache(self):
        r1 = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=true", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r1.headers.get("x-cache"), "MISS")
        self.assertEqual(r1.headers.get("content-encoding"), "gzip")
        r2 = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=true", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r2.headers.get("x-cache"), "HIT")
        self.assertEqual(r2.headers.get("content-encoding"), "gzip")


if __name__ == "__main__":
    unittest.main()
