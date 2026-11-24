"""
Uso do sistema (painel de Acessos): log de buscas enriquecido, série temporal diária
e buscas sem resultado.

Cobre crud.log_search / get_usage_timeseries / get_zero_result_searches e os
endpoints POST /analytics/log-search, GET /analytics/usage-timeseries,
GET /analytics/zero-result-searches.
"""
import json
import unittest
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.auth import require_admin
from backend.database import crud
from backend.database.models import (
    AccessLog, AnalysisLog, Base, Publication, SearchLog, UsageEvent, User,
)
from backend.main import app, get_db

NOW = datetime(2026, 11, 20, 15, 0, 0)


class _DbCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()
        self.engine.dispose()


class TestLogSearch(_DbCase):
    def test_grava_modo_resultados_e_filtros(self):
        entry = crud.log_search(
            self.db, "  educação  ", mode="semantic", result_count=12,
            filters=json.dumps({"universidade": "FURB", "ppg": ""}),
        )
        self.assertIsNotNone(entry)
        row = self.db.query(SearchLog).one()
        self.assertEqual(row.query, "educação")
        self.assertEqual(row.mode, "semantic")
        self.assertEqual(row.result_count, 12)
        self.assertEqual(json.loads(row.filters), {"universidade": "FURB"})

    def test_termo_curto_nao_grava(self):
        self.assertIsNone(crud.log_search(self.db, " ab "))
        self.assertEqual(self.db.query(SearchLog).count(), 0)

    def test_valores_invalidos_viram_null(self):
        crud.log_search(self.db, "saúde", mode="hack", result_count=-1, filters="{nao json")
        row = self.db.query(SearchLog).one()
        self.assertIsNone(row.mode)
        self.assertIsNone(row.result_count)
        self.assertIsNone(row.filters)

    def test_filtros_vazios_viram_null(self):
        crud.log_search(self.db, "saúde", filters=json.dumps({"ppg": ""}))
        self.assertIsNone(self.db.query(SearchLog).one().filters)


class TestUsageTimeseries(_DbCase):
    def setUp(self):
        super().setUp()
        pub = Publication(titulo="T", autor="A", fonte_url="http://t/1")
        self.db.add(pub)
        self.db.commit()
        today = NOW
        yesterday = NOW - timedelta(days=1)
        old = NOW - timedelta(days=40)
        self.db.add_all([
            SearchLog(query="a1", timestamp=today),
            SearchLog(query="a2", timestamp=today),
            SearchLog(query="a3", timestamp=yesterday),
            SearchLog(query="velho", timestamp=old),
            AccessLog(publication_id=pub.id, timestamp=today),
            AnalysisLog(publication_id=pub.id, timestamp=yesterday),
            UsageEvent(event="login", session_id="sess-aaaa", timestamp=today),
            UsageEvent(event="busca", session_id="sess-aaaa", timestamp=today),
            UsageEvent(event="busca", session_id="sess-bbbb", timestamp=today),
            UsageEvent(event="analise", session_id=None, timestamp=today),
        ])
        self.db.commit()

    def test_um_item_por_dia_com_zeros(self):
        series = crud.get_usage_timeseries(self.db, days=7, now=NOW)
        self.assertEqual(len(series), 7)
        self.assertEqual(series[0]["date"], "2026-11-14")
        self.assertEqual(series[-1]["date"], "2026-11-20")
        self.assertEqual(series[0]["buscas"], 0)

    def test_contagens_por_dia(self):
        by_date = {d["date"]: d for d in crud.get_usage_timeseries(self.db, days=7, now=NOW)}
        self.assertEqual(by_date["2026-11-20"], {
            "date": "2026-11-20", "sessoes": 2, "buscas": 2, "visualizacoes": 1, "analises": 0, "logins": 1,
        })
        self.assertEqual(by_date["2026-11-19"]["buscas"], 1)
        self.assertEqual(by_date["2026-11-19"]["analises"], 1)

    def test_fora_da_janela_nao_conta(self):
        total = sum(d["buscas"] for d in crud.get_usage_timeseries(self.db, days=30, now=NOW))
        self.assertEqual(total, 3)


class TestZeroResultSearches(_DbCase):
    def test_agrupa_e_ordena_por_frequencia(self):
        for q, n in [("quântica", 0), ("quântica", 0), ("educação", 5), ("xyz abc", 0), ("antigo", None)]:
            crud.log_search(self.db, q, result_count=n)
        result = crud.get_zero_result_searches(self.db)
        self.assertEqual([r["term"] for r in result], ["quântica", "xyz abc"])
        self.assertEqual(result[0]["count"], 2)


class TestUsageEndpoints(_DbCase):
    def setUp(self):
        super().setUp()

        def override_get_db():
            yield self.db

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def test_log_search_aceita_parametros_novos(self):
        r = self.client.post("/analytics/log-search", params={
            "query": "inteligência artificial", "mode": "keyword", "result_count": 0,
            "filters": json.dumps({"universidade": "FURB"}),
        })
        self.assertEqual(r.status_code, 200)
        row = self.db.query(SearchLog).one()
        self.assertEqual((row.mode, row.result_count), ("keyword", 0))

    def test_log_search_compat_so_query(self):
        r = self.client.post("/analytics/log-search", params={"query": "educação"})
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(self.db.query(SearchLog).one().result_count)

    def test_endpoints_admin_exigem_auth(self):
        self.assertEqual(self.client.get("/analytics/usage-timeseries").status_code, 401)
        self.assertEqual(self.client.get("/analytics/zero-result-searches").status_code, 401)

    def test_endpoints_admin(self):
        app.dependency_overrides[require_admin] = lambda: User(username="adm", role="admin")
        crud.log_search(self.db, "sem nada", result_count=0)
        r = self.client.get("/analytics/usage-timeseries", params={"days": 3})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 3)
        r = self.client.get("/analytics/zero-result-searches")
        self.assertEqual(r.json()[0]["term"], "sem nada")


if __name__ == "__main__":
    unittest.main()


class TestLogEvent(_DbCase):
    def test_grava_evento_e_limpa_props(self):
        entry = crud.log_event(
            self.db, "analise", session_id="abc-12345", user_id=None,
            props={"aspecto": "tematica", "lista": [1, 2], "longo": "x" * 300},
        )
        props = json.loads(entry.props)
        self.assertEqual(props["aspecto"], "tematica")
        self.assertNotIn("lista", props)
        self.assertEqual(len(props["longo"]), 100)

    def test_ignora_evento_desconhecido_e_sessao_invalida(self):
        self.assertIsNone(crud.log_event(self.db, "qualquer_coisa"))
        entry = crud.log_event(self.db, "busca", session_id="<script>")
        self.assertIsNone(entry.session_id)


class TestEngagementSummary(_DbCase):
    def test_sessoes_conversao_e_analises(self):
        t = NOW - timedelta(hours=1)
        user = User(username="u", hashed_password="x", ocupacao="o", nivel_escolaridade="n")
        self.db.add(user)
        self.db.commit()
        self.db.add_all([
            # sessão anônima: busca e depois abre PDF (converteu)
            UsageEvent(event="busca", session_id="anon-0001", timestamp=t),
            UsageEvent(event="abrir_pdf", session_id="anon-0001", timestamp=t + timedelta(minutes=1)),
            # sessão anônima: abre PDF antes de buscar (não conta como conversão)
            UsageEvent(event="abrir_pdf", session_id="anon-0002", timestamp=t),
            UsageEvent(event="busca", session_id="anon-0002", timestamp=t + timedelta(minutes=1)),
            # sessão logada: só análises
            UsageEvent(event="analise", session_id="logd-0001", user_id=user.id, timestamp=t,
                       props=json.dumps({"aspecto": "tematica"})),
            UsageEvent(event="analise", session_id="logd-0001", user_id=user.id, timestamp=t,
                       props=json.dumps({"aspecto": "tematica"})),
            UsageEvent(event="analise_config", session_id="logd-0001", user_id=user.id, timestamp=t,
                       props=json.dumps({"motor": "tfidf", "dataset": "reduzido"})),
            # fora da janela
            UsageEvent(event="busca", session_id="old-00001", timestamp=NOW - timedelta(days=60)),
        ])
        self.db.commit()

        s = crud.get_engagement_summary(self.db, days=30, now=NOW)
        self.assertEqual(s["sessions"], 3)
        self.assertEqual(s["logged_sessions"], 1)
        self.assertEqual(s["anonymous_sessions"], 2)
        self.assertEqual(s["search_sessions"], 2)
        self.assertEqual(s["search_to_pdf_sessions"], 1)
        self.assertEqual(s["analyses"], [{"aspecto": "tematica", "count": 2}])
        self.assertEqual(s["engines"], [{"motor": "tfidf", "count": 1}])
        self.assertEqual(s["datasets"], [{"dataset": "reduzido", "count": 1}])


class TestSearchInsights(_DbCase):
    def test_modos_tendencia_filtros_e_perfil(self):
        user = User(username="u", hashed_password="x", ocupacao="estudante", nivel_escolaridade="n")
        self.db.add(user)
        self.db.commit()
        cur = NOW - timedelta(days=1)
        prev = NOW - timedelta(days=10)
        self.db.add_all([
            SearchLog(query="Educação", mode="keyword", result_count=3, timestamp=cur,
                      filters=json.dumps({"universidade": "FURB"})),
            SearchLog(query="educação", mode="semantic", result_count=0, timestamp=cur, user_id=user.id),
            SearchLog(query="saúde", mode="keyword", result_count=0, timestamp=cur),
            SearchLog(query="saúde", mode="keyword", result_count=2, timestamp=prev),
            SearchLog(query="saúde", mode="keyword", result_count=2, timestamp=prev),
        ])
        self.db.commit()

        r = crud.get_search_insights(self.db, days=7, now=NOW)
        modes = {m["mode"]: m for m in r["modes"]}
        self.assertEqual(modes["keyword"], {"mode": "keyword", "count": 2, "zero": 1})
        self.assertEqual(modes["semantic"]["zero"], 1)
        # "educação" cresceu (0 → 2); "saúde" caiu (2 → 1)
        self.assertEqual(r["trending"][0], {"term": "educação", "count": 2, "previous": 0})
        self.assertEqual(r["trending"][-1], {"term": "saúde", "count": 1, "previous": 2})
        self.assertEqual(r["filters"], [{"filter": "universidade: FURB", "count": 1}])
        perfis = {p["perfil"]: p for p in r["by_profile"]}
        self.assertEqual(perfis["Sem login"]["count"], 2)
        self.assertEqual(perfis["estudante"]["top_terms"], ["educação"])


class TestCollectionInterest(_DbCase):
    def test_agrega_por_ppg_e_universidade(self):
        from backend.database.models import PPG, SavedPublication, University

        uni = University(name="Universidade Regional de Blumenau", acronym="FURB")
        self.db.add(uni)
        self.db.flush()
        ppg_a = PPG(nome_programa="Educação", university_id=uni.id)
        ppg_b = PPG(nome_programa="Administração", university_id=uni.id)
        self.db.add_all([ppg_a, ppg_b])
        self.db.flush()
        pa = Publication(titulo="A", autor="x", fonte_url="http://a", ppg_id=ppg_a.id)
        pb = Publication(titulo="B", autor="x", fonte_url="http://b", ppg_id=ppg_b.id)
        user = User(username="u", hashed_password="x", ocupacao="o", nivel_escolaridade="n")
        self.db.add_all([pa, pb, user])
        self.db.flush()
        t = NOW - timedelta(days=1)
        self.db.add_all([
            AccessLog(publication_id=pa.id, timestamp=t),
            AccessLog(publication_id=pa.id, timestamp=t),
            AnalysisLog(publication_id=pb.id, timestamp=t),
            SavedPublication(publication_id=pa.id, user_id=user.id, saved_at=t),
            AccessLog(publication_id=pb.id, timestamp=NOW - timedelta(days=90)),
        ])
        self.db.commit()

        r = crud.get_collection_interest(self.db, days=30, now=NOW)
        self.assertEqual(r["ppgs"][0], {
            "ppg": "Educação", "universidade": "FURB", "views": 2, "saves": 1, "analyses": 0, "total": 3,
        })
        self.assertEqual(r["ppgs"][1]["total"], 1)
        self.assertEqual(r["universities"], [{
            "universidade": "FURB", "views": 2, "saves": 1, "analyses": 1, "total": 4,
        }])


class TestEventEndpoints(_DbCase):
    def setUp(self):
        super().setUp()

        def override_get_db():
            yield self.db

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def test_post_event_anonimo(self):
        r = self.client.post("/analytics/event", json={
            "event": "analise", "session_id": "abcd-1234", "props": {"aspecto": "topologia"},
        })
        self.assertEqual(r.status_code, 200)
        row = self.db.query(UsageEvent).one()
        self.assertIsNone(row.user_id)
        self.assertEqual(row.session_id, "abcd-1234")

    def test_post_event_desconhecido_400(self):
        r = self.client.post("/analytics/event", json={"event": "hack"})
        self.assertEqual(r.status_code, 400)

    def test_resumos_exigem_admin(self):
        for path in ("/analytics/engagement", "/analytics/search-insights", "/analytics/collection-interest"):
            self.assertIn(self.client.get(path).status_code, (401, 403), path)

    def test_resumos_com_admin(self):
        app.dependency_overrides[require_admin] = lambda: User(id=1, username="admin", role="admin")
        for path in ("/analytics/engagement", "/analytics/search-insights", "/analytics/collection-interest"):
            r = self.client.get(path, params={"days": 7})
            self.assertEqual(r.status_code, 200, path)
            self.assertEqual(r.json()["days"], 7)
