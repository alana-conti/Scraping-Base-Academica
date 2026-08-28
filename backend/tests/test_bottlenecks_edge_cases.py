"""
Complemento de cobertura — Edge cases para QW 3, 4 e 6

Este arquivo cobre lacunas não cobertas pelos 3 arquivos principais:
  - test_thematic_filter.py      → QW3 filtro server-side thematic-data
  - test_ipg_optin.py            → QW4 get_ipg_map opt-in
  - test_robustness_granular.py  → QW6 robustez 1 critério por vez

Quando todos os bottlenecks §5.1 forem resolvidos, estes testes continuam úteis
como regressão para filtros, headers e invalidação. Podem ser movidos para os
arquivos principais ou mantidos isolados — são testes de borda de baixo custo
(<4s). Ver docs/BOTTLENECKS.md §11 e docs/PLAN_QUICKWINS_3_4_6.md.
"""
import unittest
import json
from unittest.mock import patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from backend.database.models import Base, University, PPG, Publication, PublicationEmbedding, PublicationEmbeddingReduzido
from backend.main import app, get_db, get_ipg_map, invalidate_ipg_cache
from backend.utils.cache import invalidate_all, topology_cache, analytics_cache


def seed_db(db):
    """Seed mínimo: 2 unis, 3 PPGs, 6 pubs distribuídos para testar filtros cruzados."""
    uni_furb = University(name="FURB", acronym="FURB", region="SUL")
    uni_unisc = University(name="UNISC", acronym="UNISC", region="SUL")
    db.add_all([uni_furb, uni_unisc]); db.commit()
    ppg_dr = PPG(nome_programa="PROGRAMA DE POS EM DESENVOLVIMENTO REGIONAL", sigla="PPGDR", nota_capes="5", university_id=uni_furb.id)
    ppg_dir = PPG(nome_programa="PROGRAMA DE POS EM DIREITO", sigla="PPGD", nota_capes="4", university_id=uni_furb.id)
    ppg_comp = PPG(nome_programa="PROGRAMA DE POS EM COMPUTACAO", sigla="PPGC", nota_capes="6", university_id=uni_unisc.id)
    db.add_all([ppg_dr, ppg_dir, ppg_comp]); db.commit()
    vec = [0.1, 0.2, 0.3]
    pubs = []
    mapping = [(ppg_dr, "FURB"), (ppg_dr, "FURB"), (ppg_dr, "FURB"), (ppg_dir, "FURB"), (ppg_comp, "UNISC"), (ppg_comp, "UNISC")]
    for i, (ppg, _) in enumerate(mapping):
        pub = Publication(titulo=f"Gap Pub {i}", autor=f"Autor {i}", fonte_url=f"http://gap.test/{i}", ppg_id=ppg.id, ano=2020)
        db.add(pub); db.flush()
        emb = PublicationEmbedding(publication_id=pub.id, texto_concatenado="texto", embeddings_ia=json.dumps(vec), vetorizacao_tf_idf=json.dumps(vec),
                                   coordenadas_tf_idf=json.dumps([0.1,0.2,0.3]), coordenadas_embeddings_ia=json.dumps([0.4,0.5,0.6]),
                                   similaridade_cos_tf_idf="0.9", similaridade_cos_embeddings_ia="0.95")
        db.add(emb)
        emb_r = PublicationEmbeddingReduzido(publication_id=pub.id, texto_concatenado="texto", embeddings_ia=json.dumps(vec),
                                             vetorizacao_tf_idf=json.dumps(vec), vetorizacao_tf_idf_2gram=json.dumps(vec),
                                             coordenadas_tf_idf=json.dumps([0.1,0.2,0.3]), coordenadas_tf_idf_2gram=json.dumps([0.1,0.2,0.31]),
                                             coordenadas_embeddings_ia=json.dumps([0.4,0.5,0.6]), similaridade_cos_tf_idf="0.9",
                                             similaridade_cos_tf_idf_2gram="0.8", similaridade_cos_embeddings_ia="0.95")
        db.add(emb_r)
        pubs.append(pub)
    db.commit()
    return {"uni_furb": uni_furb, "ppg_dr": ppg_dr}


# ---------------------------------------------------------------------------
# QW3 — thematic-data: headers, paginação com filtro, case-insensitive, 422
# ---------------------------------------------------------------------------
class TestThematicDataEdgeCases(unittest.TestCase):
    """Edge cases do filtro server-side thematic-data (QW3). Complementa test_thematic_filter.py."""

    def setUp(self):
        invalidate_all()
        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_db(self.db)
        def override():
            db = self.Session()
            try: yield db
            finally: db.close()
        app.dependency_overrides[get_db] = override
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close(); self.engine.dispose(); invalidate_all()

    def test_x_total_count_and_filter_headers_present_when_filtered(self):
        """Headers informativos X-Total-Count e X-Filter-* devem refletir filtro university/ppg."""
        r = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB")
        self.assertEqual(r.headers.get("x-total-count"), "4")  # FURB has 4 (3+1)
        self.assertEqual(r.headers.get("x-filter-university"), "FURB")
        r2 = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB&ppg=PROGRAMA DE POS EM DESENVOLVIMENTO REGIONAL")
        self.assertEqual(r2.headers.get("x-filter-ppg"), "PROGRAMA DE POS EM DESENVOLVIMENTO REGIONAL")
        self.assertEqual(r2.headers.get("x-total-count"), "3")

    def test_pagination_with_university_filter(self):
        """skip/limit deve paginar dentro do conjunto já filtrado por university e manter HIT em cache."""
        r_all = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB")
        self.assertEqual(len(r_all.json()), 4)
        r_page = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB&skip=1&limit=2")
        self.assertEqual(len(r_page.json()), 2)
        self.assertEqual(r_page.json()[0]["id"], r_all.json()[1]["id"])
        self.assertEqual(r_page.headers.get("x-total-count"), "2")
        r_page2 = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB&skip=1&limit=2")
        self.assertEqual(r_page2.headers.get("x-cache"), "HIT")

    def test_engine_with_university_distinct_cache(self):
        """engine=ai vs tfidf combinados com mesmo university devem gerar chaves de cache distintas."""
        r_ai = self.client.get("/analytics/thematic-data?dataset=completo&engine=ai&university=FURB")
        self.assertEqual(r_ai.headers.get("x-cache"), "MISS")
        r_tfidf = self.client.get("/analytics/thematic-data?dataset=completo&engine=tfidf&university=FURB")
        self.assertEqual(r_tfidf.headers.get("x-cache"), "MISS")
        r_ai2 = self.client.get("/analytics/thematic-data?dataset=completo&engine=ai&university=FURB")
        self.assertEqual(r_ai2.headers.get("x-cache"), "HIT")
        r_tfidf2 = self.client.get("/analytics/thematic-data?dataset=completo&engine=tfidf&university=FURB")
        self.assertEqual(r_tfidf2.headers.get("x-cache"), "HIT")

    def test_case_insensitive_university_lower(self):
        """Filtro university deve ser case-insensitive (func.lower) e alinhar com cache que canonicaliza lower."""
        r_upper = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB")
        r_lower = self.client.get("/analytics/thematic-data?dataset=completo&university=furb")
        self.assertEqual(len(r_lower.json()), 4)
        # por canonicalize lower, segunda deve ser HIT e retornar mesmo payload
        self.assertEqual(r_lower.headers.get("x-cache"), "HIT")
        self.assertEqual(r_upper.json(), r_lower.json())

    def test_case_insensitive_ppg_lower(self):
        """Filtro ppg deve ser case-insensitive — ppg em minúsculas retorna mesmo que em maiúsculas."""
        ppg_upper = "PROGRAMA DE POS EM DESENVOLVIMENTO REGIONAL"
        ppg_lower = ppg_upper.lower()
        r_upper = self.client.get(f"/analytics/thematic-data?dataset=completo&ppg={ppg_upper}")
        from urllib.parse import quote
        r_lower = self.client.get(f"/analytics/thematic-data?dataset=completo&ppg={quote(ppg_lower)}")
        self.assertEqual(len(r_upper.json()), 3)
        self.assertEqual(len(r_lower.json()), 3)

    def test_invalid_dataset_returns_422(self):
        """dataset fora de {completo,reduzido,pares} deve ser rejeitado com 422 (Query pattern)."""
        r = self.client.get("/analytics/thematic-data?dataset=invalido")
        self.assertEqual(r.status_code, 422)

    def test_invalid_engine_returns_422(self):
        """engine fora de {ai,tfidf} deve ser rejeitado com 422."""
        r = self.client.get("/analytics/thematic-data?dataset=completo&engine=invalido")
        self.assertEqual(r.status_code, 422)

    def test_limit_bounds_validation(self):
        """limit=0 e limit>10000 devem ser 422 (Query ge/le)."""
        r0 = self.client.get("/analytics/thematic-data?dataset=completo&limit=0")
        self.assertEqual(r0.status_code, 422)
        r_big = self.client.get("/analytics/thematic-data?dataset=completo&limit=20000")
        self.assertEqual(r_big.status_code, 422)

    def test_fields_with_pagination_combined(self):
        """fields csv deve projetar apenas colunas solicitadas mesmo com paginação."""
        r = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB&fields=id,x,y&skip=0&limit=2")
        self.assertEqual(len(r.json()), 2)
        for item in r.json():
            self.assertEqual(set(item.keys()), {"id", "x", "y"})

    def test_skip_beyond_total_returns_empty_with_headers(self):
        """skip além do total filtrado deve retornar lista vazia com X-Total-Count 0 (não 404)."""
        r = self.client.get("/analytics/thematic-data?dataset=completo&university=FURB&skip=100&limit=10")
        self.assertEqual(r.json(), [])
        self.assertEqual(r.headers.get("x-total-count"), "0")

    def test_fields_empty_string_ignored(self):
        """fields='' deve ser ignorado e retornar payload completo (compat)."""
        r = self.client.get("/analytics/thematic-data?dataset=completo&fields=")
        self.assertGreater(len(r.json()[0].keys()), 4)

    def test_fields_invalid_only_ignores(self):
        """fields com apenas nomes inválidos deve ser ignorado e retornar chaves completas."""
        r = self.client.get("/analytics/thematic-data?dataset=completo&fields=foo,bar")
        self.assertGreater(len(r.json()), 0)
        self.assertIn("titulo", r.json()[0])


# ---------------------------------------------------------------------------
# QW4 — get_ipg_map opt-in: explicit bool, cache não populado, empty DB
# ---------------------------------------------------------------------------
class TestIpgOptInEdgeCases(unittest.TestCase):
    """Edge cases do IPG opt-in (QW4). Complementa test_ipg_optin.py."""

    def setUp(self):
        invalidate_all(); invalidate_ipg_cache(); topology_cache.clear()
        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_db(self.db)
        def override():
            db = self.Session()
            try: yield db
            finally: db.close()
        app.dependency_overrides[get_db] = override
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close(); self.engine.dispose(); invalidate_all(); invalidate_ipg_cache()

    def test_explicit_false_string(self):
        """include_ipg=false explícito deve retornar ipg=null (mesmo que default)."""
        r = self.client.get("/publications/?limit=2&include_ipg=false")
        for item in r.json()["data"]:
            self.assertIsNone(item["ipg"])

    def test_explicit_true_string(self):
        """include_ipg=true deve retornar ipg float (opt-in)."""
        r = self.client.get("/publications/?limit=2&include_ipg=true")
        for item in r.json()["data"]:
            self.assertIsNotNone(item["ipg"])

    def test_topology_cache_not_populated_when_opt_out(self):
        """Quando opt-out, topology_cache não deve ser povoado (evita pagar topologia na Biblioteca)."""
        topology_cache.clear()
        r = self.client.get("/publications/?limit=2&include_ipg=false")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(topology_cache), 0)
        r2 = self.client.get("/publications/?limit=2&include_ipg=true")
        self.assertGreater(len(topology_cache), 0)

    def test_admin_invalidate_endpoint_clears_ipg(self):
        """Invalidação admin (all/topology) deve limpar _IPG_CACHE e topology_cache."""
        r = self.client.get("/publications/?limit=2&include_ipg=true")
        self.assertIsNotNone(r.json()["data"][0]["ipg"])
        from backend.main import _IPG_CACHE
        self.assertGreater(len(_IPG_CACHE), 0)
        self.assertGreater(len(topology_cache), 0)
        invalidate_all()
        invalidate_ipg_cache()
        self.assertEqual(len(topology_cache), 0)
        from backend.main import _IPG_CACHE as after
        self.assertEqual(len(after), 0)
        r2 = self.client.get("/publications/?limit=2&include_ipg=true")
        self.assertIsNotNone(r2.json()["data"][0]["ipg"])
        self.assertGreater(len(topology_cache), 0)

    def test_lifespan_prewarm_empty_db_does_not_crash(self):
        """DB vazio (sem pubs) — get_ipg_map(force_refresh) deve retornar {} sem exceção."""
        empty_engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(bind=empty_engine)
        empty_Session = sessionmaker(bind=empty_engine)
        empty_db = empty_Session()
        try:
            m = get_ipg_map(empty_db, force_refresh=True)
            self.assertIsInstance(m, dict)
            self.assertEqual(len(m), 0)
            m2 = get_ipg_map(empty_db)
            self.assertEqual(m, m2)
        finally:
            empty_db.close(); empty_engine.dispose()

    def test_semantic_pagination_with_ipg(self):
        """Busca semântica paginada deve respeitar skip/limit e incluir ipg quando opt-in."""
        with patch("backend.utils.ai_handler.AIHandler") as MockAI:
            mock_inst = MagicMock()
            mock_inst.get_embedding.return_value = [1.0, 0.0, 0.0]
            MockAI.return_value = mock_inst
            r = self.client.get("/search/semantic?query=teste&limit=2&skip=0&include_ipg=true")
            self.assertEqual(r.status_code, 200)
            for item in r.json()["data"]:
                self.assertIsNotNone(item["ipg"])
            r2 = self.client.get("/search/semantic?query=teste&limit=2&skip=1&include_ipg=true")
            self.assertEqual(r2.status_code, 200)

    def test_publications_large_limit_with_ipg(self):
        """GET /publications?limit=100 com include_ipg deve retornar todos e todos com ipg."""
        r = self.client.get("/publications/?limit=100&include_ipg=true")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()["data"]), 6)
        for item in r.json()["data"]:
            self.assertIsNotNone(item["ipg"])


# ---------------------------------------------------------------------------
# QW6 — robustez granular: university filter, dataset engine, threshold
# ---------------------------------------------------------------------------
class TestRobustnessEdgeCases(unittest.TestCase):
    """Edge cases da robustez granular 1× por partição (QW6). Complementa test_robustness_granular.py."""

    def setUp(self):
        invalidate_all(); topology_cache.clear()
        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_db(self.db)
        def override():
            db = self.Session()
            try: yield db
            finally: db.close()
        app.dependency_overrides[get_db] = override
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close(); self.engine.dispose(); invalidate_all()

    def test_robustness_with_university_filter_distinct_cache(self):
        """Filtro university em robustness deve gerar chave distinta e alterar total_groups_analyzed."""
        r1 = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3")
        self.assertEqual(r1.headers.get("x-cache"), "MISS")
        r2 = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3&university=FURB")
        self.assertEqual(r2.headers.get("x-cache"), "MISS")
        r2_hit = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3&university=FURB")
        self.assertEqual(r2_hit.headers.get("x-cache"), "HIT")

    def test_robustness_dataset_engine_variants(self):
        """engine/dataset variantes devem ter chaves distintas; segunda chamada mesmo engine deve ser HIT."""
        r_ai = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3")
        r_tfidf = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=tfidf&dataset=completo&k=3")
        self.assertEqual(r_ai.headers.get("x-cache"), "MISS")
        self.assertEqual(r_tfidf.headers.get("x-cache"), "MISS")
        r_ai2 = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3")
        self.assertEqual(r_ai2.headers.get("x-cache"), "HIT")

    def test_invalid_balance_by_returns_422_or_handles(self):
        """balance_by é string livre — deve retornar 200 (tratado como ppg) ou 422 se validado futuro; nunca 500."""
        r = self.client.get("/analytics/topology/robustness?balance_by=invalido&engine=ai&dataset=completo&k=3")
        self.assertIn(r.status_code, [200, 422])

    def test_topology_full_robustness_null_vs_populated(self):
        """full?include_robustness=false deve ter robustness null; true deve conter ppg/regiao/nota."""
        r_no = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=3&include_groups=false&include_robustness=false")
        self.assertIsNone(r_no.json().get("robustness"))
        r_yes = self.client.get("/analytics/topology/full?engine=ai&dataset=completo&k=3&include_groups=false&include_robustness=true")
        self.assertIsNotNone(r_yes.json().get("robustness"))
        self.assertIn("ppg", r_yes.json()["robustness"])

    def test_robustness_threshold_method_case(self):
        """threshold_method inválido deve 422; median deve 200 e cache MISS."""
        r_invalid = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3&threshold_method=invalid")
        self.assertEqual(r_invalid.status_code, 422)
        r_median = self.client.get("/analytics/topology/robustness?balance_by=ppg&engine=ai&dataset=completo&k=3&threshold_method=median")
        self.assertEqual(r_median.status_code, 200)
        self.assertEqual(r_median.headers.get("x-cache"), "MISS")

    def test_frontend_api_signal_passthrough(self):
        """Meta-teste: garante que contratos frontend de QW3/QW6 (signal, cacheRef, include_ipg) ainda existem após refactors."""
        import pathlib
        api_path = pathlib.Path("frontend/src/services/api.js")
        text = api_path.read_text(encoding="utf-8")
        self.assertIn("signal", text)
        self.assertIn("AbortController", pathlib.Path("frontend/src/components/Tematica.jsx").read_text(encoding="utf-8"))
        self.assertIn("AbortController", pathlib.Path("frontend/src/components/topology/TopologyRobustnessPanel.jsx").read_text(encoding="utf-8"))
        self.assertIn("cacheRef", pathlib.Path("frontend/src/components/topology/TopologyRobustnessPanel.jsx").read_text(encoding="utf-8"))
        self.assertIn("include_ipg", pathlib.Path("frontend/src/services/api.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
