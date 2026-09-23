"""
Cobre backend/topology/cache_builder.py: build_single_run (run + linhas),
idempotência sem force e poda de runs antigos.
"""
import json
import unittest

import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.models import (
    Base,
    PublicationTopologyCache,
    TopologyAnalysisRun,
)
from backend.topology.cache_builder import build_single_run, latest_run
from backend.utils.cache import invalidate_all, topology_cache

from backend.tests.topology.helpers import seed_db


class TestCacheBuilder(unittest.TestCase):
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
        self.pubs = seed_db(self.db)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_build_creates_run_and_rows(self):
        """build deve criar 1 run (com centroide/thresholds) + 1 linha por pub."""
        res = build_single_run(self.db, engine="ai", dataset="completo")
        self.assertEqual(res["status"], "built")
        self.assertEqual(res["publications"], len(self.pubs))
        run = latest_run(self.db, "ai", "completo", 10, "mean")
        self.assertIsNotNone(run)
        self.assertIsNotNone(run.global_centroid)
        self.assertEqual(len(json.loads(run.global_centroid)), 8)
        self.assertEqual(run.embedding_count, len(self.pubs))
        self.assertLessEqual(run.p20_ipg, run.p80_ipg)
        n_rows = (
            self.db.query(PublicationTopologyCache)
            .filter(PublicationTopologyCache.run_id == run.id)
            .count()
        )
        self.assertEqual(n_rows, len(self.pubs))

    def test_build_idempotent_without_force(self):
        """Segundo build sem force deve pular; com force deve criar novo run e podar."""
        first = build_single_run(self.db, engine="ai", dataset="completo")
        skipped = build_single_run(self.db, engine="ai", dataset="completo")
        self.assertEqual(skipped["status"], "skipped")
        second = build_single_run(
            self.db, engine="ai", dataset="completo", force=True, keep_runs=1
        )
        self.assertEqual(second["status"], "built")
        self.assertNotEqual(first["run_id"], second["run_id"])
        n_runs = self.db.query(TopologyAnalysisRun).count()
        self.assertEqual(n_runs, 1)


if __name__ == "__main__":
    unittest.main()
