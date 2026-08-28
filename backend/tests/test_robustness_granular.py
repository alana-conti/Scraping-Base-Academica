import unittest
import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from backend.database.models import Base, University, PPG, Publication, PublicationEmbedding
from backend.main import app, get_db
from backend.utils.cache import invalidate_all, topology_cache


def seed_robustness_db(db):
    # 3 uni, 3 ppg, 6 pubs across groups to allow ppg/regiao/nota partitions
    uni_sul = University(name="FURB", acronym="FURB", region="SUL")
    uni_sudeste = University(name="UFRJ", acronym="UFRJ", region="SUDESTE")
    uni_nordeste = University(name="UFRN", acronym="UFRN", region="NORDESTE")
    db.add_all([uni_sul, uni_sudeste, uni_nordeste])
    db.commit()
    ppg_a = PPG(nome_programa="PPG A", sigla="PPGA", nota_capes="5", university_id=uni_sul.id)
    ppg_b = PPG(nome_programa="PPG B", sigla="PPGB", nota_capes="6", university_id=uni_sudeste.id)
    ppg_c = PPG(nome_programa="PPG C", sigla="PPGC", nota_capes="4", university_id=uni_nordeste.id)
    db.add_all([ppg_a, ppg_b, ppg_c])
    db.commit()
    # 2 pubs per ppg with distinct vectors to give variation
    vecs = [
        [1.0, 0.0, 0.0],
        [0.95, 0.05, 0.0],
        [0.0, 1.0, 0.0],
        [0.05, 0.95, 0.0],
        [0.5, 0.5, 0.0],
        [0.45, 0.55, 0.0],
    ]
    ppgs = [ppg_a, ppg_a, ppg_b, ppg_b, ppg_c, ppg_c]
    for i, (ppg, vec) in enumerate(zip(ppgs, vecs)):
        pub = Publication(titulo=f"Pub Robust {i}", autor=f"Autor {i}", fonte_url=f"http://test.com/rob/{i}", ppg_id=ppg.id, ano=2021)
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
    db.commit()


class TestRobustnessGranular(unittest.TestCase):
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
        seed_robustness_db(self.db)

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

    def test_single_partition_distinct_cache_keys(self):
        # QW6: 1 critério por vez — cada balance_by tem cache independente
        r_ppg = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3")
        self.assertEqual(r_ppg.status_code, 200)
        self.assertEqual(r_ppg.headers.get("x-cache"), "MISS")
        r_reg = self.client.get("/analytics/topology/robustness?balance_by=regiao&engine=ai&dataset=completo&k=3")
        self.assertEqual(r_reg.headers.get("x-cache"), "MISS")
        self.assertNotEqual(r_ppg.json(), r_reg.json())
        r_nota = self.client.get("/analytics/topology/robustness?balance_by=nota&engine=ai&dataset=completo&k=3")
        self.assertEqual(r_nota.headers.get("x-cache"), "MISS")

        # segunda chamada para mesmo ppg deve ser HIT (sem repagar pipeline)
        r_ppg2 = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3")
        self.assertEqual(r_ppg2.headers.get("x-cache"), "HIT")
        self.assertEqual(r_ppg.json(), r_ppg2.json())

    def test_multicriteria_vs_single_are_distinct(self):
        r_single = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3")
        r_multi = self.client.get("/analytics/topology/robustness/multicriteria?engine=ai&dataset=completo&k=3")
        self.assertEqual(r_single.headers.get("x-cache"), "MISS")
        self.assertEqual(r_multi.headers.get("x-cache"), "MISS")
        # multicriteria retorna dict com 3 chaves: ppg, regiao, nota + multicriteria_summary
        self.assertIn("ppg", r_multi.json())
        self.assertIn("regiao", r_multi.json())
        self.assertIn("nota", r_multi.json())
        self.assertIn("multicriteria_summary", r_multi.json())
        # single não deve ser usado para popular multicriteria cache vice-versa
        r_multi2 = self.client.get("/analytics/topology/robustness/multicriteria?engine=ai&dataset=completo&k=3")
        self.assertEqual(r_multi2.headers.get("x-cache"), "HIT")
        r_single2 = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3")
        self.assertEqual(r_single2.headers.get("x-cache"), "HIT")

    def test_full_without_robustness_does_not_populate_multicriteria_cache(self):
        # Topologia.jsx pós-QW6 não deve chamar multicriteria ao abrir robustez
        r_full_no_rob = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=3&include_groups=false&include_robustness=false")
        self.assertEqual(r_full_no_rob.status_code, 200)
        self.assertIsNone(r_full_no_rob.json().get("robustness"))
        # garante que chamar full sem robustness não cria entrada para multicriteria
        # (verifica que multicriteria ainda é MISS)
        r_multi = self.client.get("/analytics/topology/robustness/multicriteria?engine=ai&dataset=completo&k=3")
        self.assertEqual(r_multi.headers.get("x-cache"), "MISS")
        # full com robustness=true deve popular multicriteria? Não, full usa _from_data, mas é separado do endpoint multicriteria
        # então full com robustness ainda deixa multicriteria MISS (cache separado) — esperado
        r_full_rob = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=3&include_groups=false&include_robustness=true")
        self.assertIsNotNone(r_full_rob.json().get("robustness"))
        r_multi2 = self.client.get("/analytics/topology/robustness/multicriteria?engine=ai&dataset=completo&k=3")
        # ainda HIT do anterior (não do full)
        self.assertEqual(r_multi2.headers.get("x-cache"), "HIT")

    def test_robustness_gzip_preserved(self):
        r = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r.headers.get("content-encoding"), "gzip")
        self.assertEqual(r.headers.get("x-cache"), "MISS")
        r2 = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r2.headers.get("x-cache"), "HIT")
        self.assertEqual(r2.headers.get("content-encoding"), "gzip")

    def test_k_and_threshold_method_distinct_keys(self):
        # QW6: k e threshold_method fazem parte da chave de cache — mesmo que payload coincida em dataset pequeno, deve ser MISS distinto
        r1 = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3&threshold_method=mean")
        r2 = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=4&threshold_method=mean")
        self.assertEqual(r1.headers.get("x-cache"), "MISS")
        self.assertEqual(r2.headers.get("x-cache"), "MISS")
        # k diferente gera chave diferente (MISS), mesmo que resultado coincida em corpus pequeno sintético
        r1_repeat = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3&threshold_method=mean")
        self.assertEqual(r1_repeat.headers.get("x-cache"), "HIT")
        r3 = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3&threshold_method=median")
        self.assertEqual(r3.headers.get("x-cache"), "MISS")


if __name__ == "__main__":
    unittest.main()
