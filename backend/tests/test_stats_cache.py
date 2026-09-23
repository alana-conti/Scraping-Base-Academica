"""
Cobre o cache em memória de GET /stats (zero peso no DB):
MISS computa 3× COUNT(*), HIT serve do stats_cache (TTL 300s),
invalidate_stats() limpa.
"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.models import Base, PPG, Publication, University
from backend.database import crud
from backend.utils.cache import stats_cache, invalidate_all, invalidate_stats


def seed_db(db):
    uni = University(name="FURB", acronym="FURB", region="SUL")
    db.add(uni)
    db.commit()
    ppg = PPG(nome_programa="PG", sigla="PG", nota_capes="5", university_id=uni.id)
    db.add(ppg)
    db.commit()
    db.add(
        Publication(
            titulo="Tese 1", autor="A", fonte_url="http://t/1",
            ppg_id=ppg.id, ano=2020, tipo_documento="Tese",
        )
    )
    db.add(
        Publication(
            titulo="Diss 1", autor="B", fonte_url="http://t/2",
            ppg_id=ppg.id, ano=2021, tipo_documento="Dissertação",
        )
    )
    db.commit()


class TestStatsCache(unittest.TestCase):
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

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_miss_then_hit(self):
        """Primeira chamada computa e povoa; segunda serve do cache."""
        self.assertEqual(len(stats_cache), 0)
        r1 = crud.get_publication_stats(self.db)
        self.assertEqual(r1, {"total": 2, "teses": 1, "dissertacoes": 1})
        self.assertEqual(len(stats_cache), 1)
        r2 = crud.get_publication_stats(self.db)
        self.assertEqual(r1, r2)
        self.assertEqual(len(stats_cache), 1)

    def test_invalidate_stats_clears(self):
        """invalidate_stats() limpa; próxima chamada recomputa."""
        crud.get_publication_stats(self.db)
        self.assertEqual(len(stats_cache), 1)
        invalidate_stats()
        self.assertEqual(len(stats_cache), 0)
        r = crud.get_publication_stats(self.db)
        self.assertEqual(r["total"], 2)

    def test_short_ttl(self):
        """TTL curto (5 min): mudanças via outros processos aparecem sem invalidação manual."""
        self.assertEqual(stats_cache.ttl, 300)


if __name__ == "__main__":
    unittest.main()
