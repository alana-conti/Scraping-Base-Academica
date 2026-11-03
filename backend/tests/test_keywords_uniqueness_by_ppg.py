"""
Exclusividade de palavras-chave por PPG em GET /analytics/keywords-by-ppg.

Palavra "exclusiva" = aparece (normalizada) nas publicações de um único PPG do sistema.
"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import crud
from backend.database.models import Base, PPG, Publication, University
from backend.utils.cache import invalidate_all


def seed_db(db):
    uni = University(name="FURB", acronym="FURB", region="SUL")
    db.add(uni)
    db.commit()
    ppgs = {}
    for sigla in ("PPGA", "PPGB", "PPGC"):
        ppg = PPG(nome_programa=f"Programa {sigla}", sigla=sigla, nota_capes="5", university_id=uni.id)
        db.add(ppg)
        db.commit()
        ppgs[sigla] = ppg.id
    rows = [
        # (sigla, palavras_chave)
        ("PPGA", "educação; saúde; robótica"),
        ("PPGA", "saúde"),  # repetida no mesmo PPG conta uma vez
        ("PPGB", "educação; genética"),
        ("PPGC", "N/A"),  # sem palavras-chave
    ]
    for i, (sigla, kw) in enumerate(rows):
        db.add(
            Publication(
                titulo=f"T{i}", autor="A", fonte_url=f"http://t/{i}",
                ppg_id=ppgs[sigla], ano=2020, palavras_chave=kw,
            )
        )
    db.commit()


class TestKeywordsUniquenessByPpg(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_db(self.db)
        self.rows = {r["sigla"]: r for r in crud.get_analytics_keywords_by_ppg(self.db)}

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_ppg_com_exclusivas(self):
        a = self.rows["PPGA"]
        self.assertEqual(a["distinct_keywords"], 3)
        self.assertEqual(a["unique_keywords"], 2)  # saúde, robótica
        self.assertEqual(a["unique_pct"], 66.67)
        self.assertEqual(a["system_distinct_keywords"], 4)
        self.assertEqual(a["system_unique_pct"], 50.0)

    def test_palavra_compartilhada_nao_e_exclusiva(self):
        b = self.rows["PPGB"]
        self.assertEqual(b["distinct_keywords"], 2)
        self.assertEqual(b["unique_keywords"], 1)  # genética; educação é de A e B
        self.assertEqual(b["unique_pct"], 50.0)
        self.assertEqual(b["system_unique_pct"], 25.0)

    def test_ppg_sem_palavras_chave_nao_divide_por_zero(self):
        c = self.rows["PPGC"]
        self.assertEqual(c["distinct_keywords"], 0)
        self.assertEqual(c["unique_keywords"], 0)
        self.assertEqual(c["unique_pct"], 0)
        self.assertEqual(c["system_unique_pct"], 0)


if __name__ == "__main__":
    unittest.main()
