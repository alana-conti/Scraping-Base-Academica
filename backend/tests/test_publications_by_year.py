"""
Denominador do gráfico "Comparação Temporal (%)" da evolução de palavras-chave.

Cobre GET /analytics/publications-by-year: conta trabalhos por ano apenas quando
há palavras-chave preenchidas (mesmo universo do numerador de keywords-evolution).
"""
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import crud
from backend.database.models import Base, PPG, Publication, University
from backend.main import app, get_db
from backend.utils.cache import invalidate_all


def seed_db(db):
    uni = University(name="FURB", acronym="FURB", region="SUL")
    db.add(uni)
    db.commit()
    ppg = PPG(nome_programa="PG", sigla="PG", nota_capes="5", university_id=uni.id)
    db.add(ppg)
    db.commit()
    rows = [
        # (ano, palavras_chave)
        (2019, "educação; saúde"),
        (2019, "educação"),
        (2019, "N/A"),  # sem palavras-chave: fora do denominador
        (2019, ""),  # idem
        (2019, None),  # idem
        (2021, "saúde"),
        (2021, "  n/a "),  # idem (com espaços e minúsculas)
        (None, "educação"),  # sem ano: fora
        (2018, "só sem ppg"),  # criada abaixo sem PPG
    ]
    for i, (ano, kw) in enumerate(rows):
        db.add(
            Publication(
                titulo=f"T{i}", autor="A", fonte_url=f"http://t/{i}",
                ppg_id=None if ano == 2018 else ppg.id, ano=ano, palavras_chave=kw,
            )
        )
    db.commit()


class TestPublicationsByYear(unittest.TestCase):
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
        seed_db(self.db)

        def override_get_db():
            yield self.db

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_conta_apenas_trabalhos_com_palavras_chave(self):
        self.assertEqual(
            crud.get_analytics_publications_by_year(self.db),
            [{"year": 2019, "total": 2}, {"year": 2021, "total": 1}],
        )

    def test_endpoint_retorna_lista_ordenada_por_ano(self):
        r = self.client.get("/analytics/publications-by-year")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [{"year": 2019, "total": 2}, {"year": 2021, "total": 1}])

    def test_denominador_cobre_numerador_da_evolucao(self):
        """Em todo ano, trabalhos com o termo <= trabalhos com palavras-chave."""
        totals = {d["year"]: d["total"] for d in crud.get_analytics_publications_by_year(self.db)}
        evo = crud.get_analytics_keyword_evolution(self.db, ["educação", "saúde"])
        for item in evo:
            for kw_data in item["keywords"].values():
                self.assertLessEqual(kw_data["total"], totals.get(item["year"], 0))

    def test_evolucao_any_conta_trabalho_com_qualquer_palavra_uma_vez(self):
        """2019: 'educação; saúde' + 'educação' -> educação=2, saúde=1, any=2 (não 3)."""
        evo = {i["year"]: i for i in crud.get_analytics_keyword_evolution(self.db, ["educação", "saúde"])}
        self.assertEqual(evo[2019]["keywords"]["educação"]["total"], 2)
        self.assertEqual(evo[2019]["keywords"]["saúde"]["total"], 1)
        self.assertEqual(evo[2019]["any"], 2)
        self.assertEqual(evo[2021]["any"], 1)
        self.assertEqual(evo[2018]["any"], 0)  # ponto de origem do gráfico

    def test_evolucao_any_com_uma_palavra_iguala_o_total_dela(self):
        for item in crud.get_analytics_keyword_evolution(self.db, ["saúde"]):
            self.assertEqual(item["any"], item["keywords"]["saúde"]["total"])


if __name__ == "__main__":
    unittest.main()
