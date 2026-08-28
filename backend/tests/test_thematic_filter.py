import unittest
import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from backend.database.models import Base, University, PPG, Publication, PublicationEmbedding, PublicationEmbeddingReduzido
from backend.main import app, get_db
from backend.utils.cache import invalidate_all


def seed_thematic_db(db):
    uni1 = University(name="FURB", acronym="FURB", region="SUL")
    uni2 = University(name="UNISC", acronym="UNISC", region="SUL")
    uni3 = University(name="UFRJ", acronym="UFRJ", region="SUDESTE")
    db.add_all([uni1, uni2, uni3])
    db.commit()
    ppg_a = PPG(nome_programa="PROGRAMA DE POS EM DESENVOLVIMENTO REGIONAL", sigla="PPGDR", nota_capes="5", university_id=uni1.id, ano_criacao=2000)
    ppg_b = PPG(nome_programa="PROGRAMA DE POS EM DIREITO", sigla="PPGD", nota_capes="4", university_id=uni1.id, ano_criacao=2005)
    ppg_c = PPG(nome_programa="PROGRAMA DE POS EM COMPUTACAO", sigla="PPGC", nota_capes="6", university_id=uni2.id, ano_criacao=2010)
    ppg_d = PPG(nome_programa="PROGRAMA DE POS EM PLANEJAMENTO URBANO", sigla="PPGPU", nota_capes="7", university_id=uni3.id, ano_criacao=2012)
    db.add_all([ppg_a, ppg_b, ppg_c, ppg_d])
    db.commit()

    pubs_ppgs = [
        (ppg_a, "FURB"),
        (ppg_a, "FURB"),
        (ppg_a, "FURB"),
        (ppg_b, "FURB"),
        (ppg_b, "FURB"),
        (ppg_c, "UNISC"),
        (ppg_c, "UNISC"),
        (ppg_d, "UFRJ"),
    ]
    vec = [0.1, 0.2, 0.3]
    for idx, (ppg, uni) in enumerate(pubs_ppgs):
        pub = Publication(
            titulo=f"Tese {idx} {uni} {ppg.sigla}",
            autor=f"Autor {idx}",
            fonte_url=f"http://test.com/tesis/{idx}",
            ppg_id=ppg.id,
            ano=2020 + (idx % 3),
            tipo_documento="Tese",
            palavras_chave="teste; tematica",
        )
        db.add(pub)
        db.flush()
        emb = PublicationEmbedding(
            publication_id=pub.id,
            texto_concatenado="texto completo teste",
            embeddings_ia=json.dumps(vec),
            vetorizacao_tf_idf=json.dumps(vec),
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_embeddings_ia=json.dumps([0.4, 0.5, 0.6]),
            similaridade_cos_tf_idf="0.9",
            similaridade_cos_embeddings_ia="0.95",
        )
        db.add(emb)
        emb_r = PublicationEmbeddingReduzido(
            publication_id=pub.id,
            texto_concatenado="texto teste",
            embeddings_ia=json.dumps(vec),
            vetorizacao_tf_idf=json.dumps(vec),
            vetorizacao_tf_idf_2gram=json.dumps(vec),
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_tf_idf_2gram=json.dumps([0.1, 0.2, 0.31]),
            coordenadas_embeddings_ia=json.dumps([0.4, 0.5, 0.6]),
            similaridade_cos_tf_idf="0.9",
            similaridade_cos_tf_idf_2gram="0.8",
            similaridade_cos_embeddings_ia="0.95",
        )
        db.add(emb_r)
    db.commit()
    return {"ppg_a": ppg_a, "ppg_b": ppg_b, "ppg_c": ppg_c, "ppg_d": ppg_d, "uni1": uni1}


class TestThematicDataServerSideFilter(unittest.TestCase):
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
        seed_thematic_db(self.db)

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

    def test_no_filter_returns_all(self):
        r = self.client.get("/analytics/thematic-data?dataset=completo")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 8)
        self.assertEqual(r.headers.get("x-cache"), "MISS")
        r2 = self.client.get("/analytics/thematic-data?dataset=completo")
        self.assertEqual(r2.headers.get("x-cache"), "HIT")

    def test_university_filter(self):
        r = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        # FURB has 5 pubs (3 PPGDR +2 PPGD)
        self.assertEqual(len(data), 5)
        for item in data:
            self.assertEqual(item["universidade"], "FURB")
        # HIT on second call same filter
        r2 = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB")
        self.assertEqual(r2.headers.get("x-cache"), "HIT")
        # different university should be MISS and different size
        r3 = self.client.get("/analytics/thematic-data?dataset=completo&university=UNISC")
        self.assertEqual(r3.headers.get("x-cache"), "MISS")
        self.assertEqual(len(r3.json()), 2)

    def test_ppg_filter_without_university(self):
        ppg_name = "PROGRAMA DE POS EM DESENVOLVIMENTO REGIONAL"
        r = self.client.get(f"/analytics/thematic-data?dataset=completo&ppg={ppg_name}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 3)
        for item in r.json():
            self.assertEqual(item["programa"], ppg_name)

    def test_combined_university_and_ppg(self):
        ppg_name = "PROGRAMA DE POS EM DESENVOLVIMENTO REGIONAL"
        # FURB + PPGDR => 3
        r = self.client.get(f"/analytics/thematic-data?dataset=completo&university=FURB&ppg={ppg_name}")
        self.assertEqual(len(r.json()), 3)
        # UNISC + same PPG name should be 0 (different uni)
        r2 = self.client.get(f"/analytics/thematic-data?dataset=completo&university=UNISC&ppg={ppg_name}")
        self.assertEqual(len(r2.json()), 0)

    def test_engine_param_distinct_cache(self):
        r_ai = self.client.get("/analytics/thematic-data?dataset=completo&engine=ai")
        self.assertEqual(r_ai.headers.get("x-cache"), "MISS")
        r_tfidf = self.client.get("/analytics/thematic-data?dataset=completo&engine=tfidf")
        self.assertEqual(r_tfidf.headers.get("x-cache"), "MISS")
        r_ai2 = self.client.get("/analytics/thematic-data?dataset=completo&engine=ai")
        self.assertEqual(r_ai2.headers.get("x-cache"), "HIT")
        # content should be same length (both return all) but cache keys distinct
        self.assertEqual(len(r_ai.json()), len(r_tfidf.json()))

    def test_fields_projection(self):
        r = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB&fields=id,x,y,z")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 5)
        for item in data:
            self.assertEqual(set(item.keys()), {"id", "x", "y", "z"})
        # full without fields has many keys
        r_full = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB")
        self.assertGreater(len(r_full.json()[0].keys()), 4)
        self.assertNotEqual(len(r.json()[0].keys()), len(r_full.json()[0].keys()))

    def test_fields_invalid_ignored(self):
        r = self.client.get("/analytics/thematic-data?dataset=completo&fields=id,nonexistent,xyz")
        self.assertEqual(r.status_code, 200)
        # only id is valid, so each item has only id
        for item in r.json():
            self.assertIn("id", item)
            self.assertNotIn("nonexistent", item)

    def test_pagination_skip_limit(self):
        r_all = self.client.get("/analytics/thematic-data?dataset=completo")
        self.assertEqual(len(r_all.json()), 8)
        r_page = self.client.get("/analytics/thematic-data?dataset=completo&skip=2&limit=3")
        self.assertEqual(len(r_page.json()), 3)
        r_page2 = self.client.get("/analytics/thematic-data?dataset=completo&skip=2&limit=3")
        self.assertEqual(r_page2.headers.get("x-cache"), "HIT")
        # first item of paginated should be 3rd of full
        self.assertEqual(r_page.json()[0]["id"], r_all.json()[2]["id"])

    def test_dataset_reduzido_and_pares(self):
        r_comp = self.client.get("/analytics/thematic-data?dataset=completo")
        r_red = self.client.get("/analytics/thematic-data?dataset=reduzido")
        r_pares = self.client.get("/analytics/thematic-data?dataset=pares")
        self.assertEqual(r_comp.status_code, 200)
        self.assertEqual(r_red.status_code, 200)
        self.assertEqual(r_pares.status_code, 200)
        self.assertEqual(len(r_comp.json()), 8)
        self.assertEqual(len(r_red.json()), 8)
        self.assertEqual(len(r_pares.json()), 8)
        # pares uses different coord column but still returns
        self.assertIn("x", r_pares.json()[0])

    def test_empty_result(self):
        r = self.client.get("/analytics/thematic-data?dataset=completo&university=UNIVERSIDADE INEXISTENTE")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])
        self.assertEqual(r.headers.get("x-total-count"), "0")

    def test_gzip_and_cache_preserved(self):
        r1 = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r1.headers.get("x-cache"), "MISS")
        self.assertEqual(r1.headers.get("content-encoding"), "gzip")
        r2 = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r2.headers.get("x-cache"), "HIT")
        self.assertEqual(r2.headers.get("content-encoding"), "gzip")
        self.assertEqual(r1.json(), r2.json())

    def test_strip_whitespace_filter(self):
        r = self.client.get("/analytics/thematic-data?dataset=completo&university= FURB ")
        self.assertEqual(r.status_code, 200)
        # strip handles whitespace — should still match FURB
        self.assertEqual(len(r.json()), 5)


if __name__ == "__main__":
    unittest.main()
