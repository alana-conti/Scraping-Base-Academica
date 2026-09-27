import unittest
import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from backend.database.models import Base, University, PPG, Publication, PublicationEmbedding, PublicationEmbeddingReduzido
from backend.main import app, get_db
from backend.tests.vectorstore.seed import seed_chroma
from backend.utils.cache import invalidate_all


def seed_topology_db(db, n_ppg_docs=4):
    uni1 = University(name="UNIVERSIDADE A", acronym="UNIA", region="SUL")
    uni2 = University(name="UNIVERSIDADE B", acronym="UNIB", region="SUDESTE")
    db.add_all([uni1, uni2])
    db.commit()
    ppg1 = PPG(nome_programa="PPG A", sigla="PPGA", nota_capes="5", university_id=uni1.id)
    ppg2 = PPG(nome_programa="PPG B", sigla="PPGB", nota_capes="6", university_id=uni2.id)
    db.add_all([ppg1, ppg2])
    db.commit()
    # n_ppg_docs docs por ppg (default 4 total = 2 per ppg)
    vectors = [
        [1.0, 0.0, 0.0],
        [0.9, 0.1, 0.0],
        [0.0, 1.0, 0.0],
        [0.1, 0.9, 0.0],
    ]
    pubs = []
    for i in range(4):
        ppg = ppg1 if i < 2 else ppg2
        pub = Publication(titulo=f"Tese {i}", autor=f"Autor {i}", fonte_url=f"http://test.com/{i}", ppg_id=ppg.id, ano=2021 + i)
        db.add(pub)
        pubs.append((pub, vectors[i]))
    db.commit()
    chroma_vecs = {}
    for pub, vec in pubs:
        emb = PublicationEmbedding(
            publication_id=pub.id,
            texto_concatenado="t",
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_embeddings_ia=json.dumps([0.1, 0.2, 0.3]),
        )
        db.add(emb)
        emb_r = PublicationEmbeddingReduzido(
            publication_id=pub.id,
            texto_concatenado="t",
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_tf_idf_2gram=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_embeddings_ia=json.dumps([0.1, 0.2, 0.3]),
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
    return {"uni1": uni1, "ppg1": ppg1, "uni2": uni2, "ppg2": ppg2}


class TestTopologyFullEndpoint(unittest.TestCase):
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
        seed_topology_db(self.db)

        # Override get_db para TestClient usar DB em-memória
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

    def test_full_campo_no_groups(self):
        r = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&threshold_method=mean&group_by=ppg&include_groups=false&include_robustness=false&skip=0&limit=10000")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn("summary", data)
        self.assertIn("documents", data)
        self.assertIn("groups", data)
        self.assertIn("thresholds", data)
        self.assertEqual(data["groups"], [])
        self.assertEqual(data["documents"]["total"], 4)
        self.assertEqual(len(data["documents"]["data"]), 4)
        self.assertEqual(data["meta"]["engine"], "ai")
        self.assertEqual(r.headers.get("x-cache"), "MISS")

    def test_full_cache_hit(self):
        url = "/analytics/topology/full?engine=ai&dataset=completo&k=2&threshold_method=mean&group_by=ppg&include_groups=true&skip=0&limit=10000"
        r1 = self.client.get(url)
        self.assertEqual(r1.headers.get("x-cache"), "MISS")
        r2 = self.client.get(url)
        self.assertEqual(r2.headers.get("x-cache"), "HIT")
        self.assertEqual(r1.json()["summary"], r2.json()["summary"])
        self.assertEqual(r1.json()["groups"], r2.json()["groups"])

    def test_full_ppg_groups_vs_legacy(self):
        full = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&group_by=ppg&include_groups=true&skip=0&limit=10000").json()
        legacy_sum = self.client.get("/analytics/topology/summary?engine=ai&dataset=completo&k=2").json()
        legacy_grp = self.client.get("/analytics/topology/groups?group_by=ppg&engine=ai&dataset=completo&k=2").json()
        legacy_docs = self.client.get("/analytics/topology/documents?engine=ai&dataset=completo&k=2&skip=0&limit=10000").json()
        self.assertEqual(full["summary"], legacy_sum)
        self.assertEqual(full["groups"], legacy_grp)
        self.assertEqual(full["documents"]["data"], legacy_docs["data"])
        self.assertEqual(full["thresholds"], legacy_sum["thresholds"])

    def test_full_regiao_vs_legacy(self):
        full = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&group_by=regiao&include_groups=true").json()
        legacy = self.client.get("/analytics/topology/groups?group_by=regiao&engine=ai&dataset=completo&k=2").json()
        self.assertEqual(full["groups"], legacy)
        self.assertEqual(len(full["groups"]), 2)

    def test_full_nota_vs_legacy(self):
        full = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&group_by=nota&include_groups=true").json()
        legacy = self.client.get("/analytics/topology/groups?group_by=nota&engine=ai&dataset=completo&k=2").json()
        self.assertEqual(full["groups"], legacy)
        self.assertEqual(len(full["groups"]), 2)

    def test_full_robustness_true_vs_legacy_multicriteria(self):
        full = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=false&include_robustness=true").json()
        legacy = self.client.get("/analytics/topology/robustness/multicriteria?engine=ai&dataset=completo&k=2").json()
        self.assertIsNotNone(full["robustness"])
        self.assertEqual(full["robustness"], legacy)

    def test_full_robustness_false_empty(self):
        full = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=false&include_robustness=false").json()
        self.assertIsNone(full["robustness"])

    def test_full_pagination_skip_limit(self):
        full_all = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=false&skip=0&limit=10000").json()
        full_paged = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=false&skip=1&limit=2").json()
        self.assertEqual(full_all["documents"]["total"], 4)
        self.assertEqual(len(full_paged["documents"]["data"]), 2)
        self.assertEqual(full_paged["documents"]["data"][0]["id"], full_all["documents"]["data"][1]["id"])
        # cache key distinto para paginação
        r1 = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=false&skip=0&limit=1")
        r2 = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=false&skip=1&limit=1")
        self.assertNotEqual(r1.json()["documents"]["data"][0]["id"], r2.json()["documents"]["data"][0]["id"])

    def test_full_filter_university_ppg(self):
        # Sem filtro: 4, com filtro UNIA/PPG A: 2
        full_all = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&group_by=ppg&include_groups=true").json()
        self.assertEqual(full_all["summary"]["total_documents"], 4)
        full_filt = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&university=UNIVERSIDADE%20A&ppg=PPG%20A&group_by=ppg&include_groups=true").json()
        self.assertEqual(full_filt["summary"]["total_documents"], 2)
        legacy = self.client.get("/analytics/topology/summary?engine=ai&dataset=completo&k=2&university=UNIVERSIDADE%20A&ppg=PPG%20A").json()
        self.assertEqual(full_filt["summary"], legacy)

    def test_full_threshold_median(self):
        mean = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&threshold_method=mean&include_groups=false").json()
        median = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&threshold_method=median&include_groups=false").json()
        self.assertNotEqual(mean["thresholds"], median["thresholds"])
        self.assertNotEqual(mean["summary"]["thresholds"], median["summary"]["thresholds"])

    def test_full_k_bounds_and_invalid(self):
        ok = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=10&include_groups=false")
        self.assertEqual(ok.status_code, 200)
        bad_low = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=0&include_groups=false")
        self.assertEqual(bad_low.status_code, 422)
        bad_high = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=51&include_groups=false")
        self.assertEqual(bad_high.status_code, 422)

    def test_full_cache_key_distinct_for_group_by(self):
        r_ppg = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&group_by=ppg&include_groups=true")
        r_reg = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&group_by=regiao&include_groups=true")
        self.assertNotEqual(r_ppg.json()["groups"], r_reg.json()["groups"])
        # MISS ambos primeira vez (chaves distintas)
        self.assertEqual(r_ppg.headers.get("x-cache"), "MISS")
        self.assertEqual(r_reg.headers.get("x-cache"), "MISS")

    def test_full_gzip_header(self):
        # payload >1000 bytes deve vir gz quando solicitado
        r = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=true", headers={"Accept-Encoding": "gzip"})
        # TestClient auto-descomprime mas header deve estar presente se payload grande
        # com 4 docs payload ~5-8KB >1000 então gzip
        self.assertEqual(r.headers.get("content-encoding"), "gzip")
        self.assertIn("x-cache", r.headers)

    def test_full_meta_fields(self):
        r = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&threshold_method=mean&group_by=ppg&include_groups=true&include_robustness=false&skip=0&limit=10").json()
        self.assertIn("meta", r)
        self.assertEqual(r["meta"]["engine"], "ai")
        self.assertEqual(r["meta"]["k"], 2)
        self.assertEqual(r["meta"]["group_by"], "ppg")
        self.assertTrue(r["meta"]["include_groups"])
        self.assertFalse(r["meta"]["include_robustness"])
        self.assertIn("generated_at", r["meta"])

    def test_legacy_still_works_after_full(self):
        self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=2&include_groups=true")
        # legados devem continuar respondendo (compat)
        r_sum = self.client.get("/analytics/topology/summary?engine=ai&dataset=completo&k=2")
        r_docs = self.client.get("/analytics/topology/documents?engine=ai&dataset=completo&k=2")
        r_groups = self.client.get("/analytics/topology/groups?group_by=ppg&engine=ai&dataset=completo&k=2")
        self.assertEqual(r_sum.status_code, 200)
        self.assertEqual(r_docs.status_code, 200)
        self.assertEqual(r_groups.status_code, 200)

    def test_full_engine_dataset_variants(self):
        # vetores tfidf/pares já seedados iguais a ia — deve retornar mesmo total
        for dataset in ["completo", "reduzido", "pares"]:
            for engine in ["ai", "tfidf"]:
                r = self.client.get(f"/analytics/topology/full?engine={engine}&dataset={dataset}&k=2&include_groups=false")
                self.assertEqual(r.status_code, 200, f"failed for {engine}/{dataset}")
                self.assertEqual(r.json()["documents"]["total"], 4)


if __name__ == "__main__":
    unittest.main()
