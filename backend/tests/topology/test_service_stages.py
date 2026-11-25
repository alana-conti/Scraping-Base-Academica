"""Cache em estágios da topologia: corpus (vetores) / k-NN (k) / tipologia (threshold)."""
import unittest
from unittest.mock import patch

import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.models import Base
from backend.tests.topology.helpers import seed_db
from backend.tests.vectorstore.seed import seed_chroma
from backend.topology import service
from backend.utils.cache import invalidate_all
from backend.vectorstore import store


class TestStagedTopologyCache(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.pubs = seed_db(self.db, n=8)

    def tearDown(self):
        invalidate_all()
        self.db.close()
        self.engine.dispose()

    def _counted(self):
        return (
            patch.object(service, "_build_corpus", wraps=service._build_corpus),
            patch.object(service, "_compute_knn_stage", wraps=service._compute_knn_stage),
        )

    def test_threshold_change_reuses_corpus_and_knn(self):
        p_corpus, p_knn = self._counted()
        with p_corpus as corpus, p_knn as knn:
            mean = service.get_topology_data(self.db, k=3, threshold_method="mean")
            median = service.get_topology_data(self.db, k=3, threshold_method="median")
        self.assertEqual(corpus.call_count, 1)
        self.assertEqual(knn.call_count, 1)
        self.assertEqual(mean["thresholds"]["method_used"], "mean")
        self.assertEqual(median["thresholds"]["method_used"], "median")
        # estágio compartilhado não é mutado entre thresholds
        self.assertIsNot(mean["metadata"][0], median["metadata"][0])

    def test_k_change_reuses_corpus_only(self):
        p_corpus, p_knn = self._counted()
        with p_corpus as corpus, p_knn as knn:
            service.get_topology_data(self.db, k=2)
            service.get_topology_data(self.db, k=4)
        self.assertEqual(corpus.call_count, 1)
        self.assertEqual(knn.call_count, 2)

    def test_filter_changes_corpus(self):
        p_corpus, _ = self._counted()
        with p_corpus as corpus:
            service.get_topology_data(self.db, k=2)
            service.get_topology_data(self.db, k=2, university="FURB")
        self.assertEqual(corpus.call_count, 2)

    def test_uncached_pipeline_ignores_caches_and_matches(self):
        cached = service.get_topology_data(self.db, k=3)
        p_corpus, _ = self._counted()
        with p_corpus as corpus:
            fresh = service.compute_topology_data_uncached(self.db, k=3)
            fresh2 = service.compute_topology_data_uncached(self.db, k=3)
        self.assertEqual(corpus.call_count, 2)
        self.assertEqual(
            [m["tipologia_quadrante"] for m in cached["metadata"]],
            [m["tipologia_quadrante"] for m in fresh["metadata"]],
        )
        self.assertEqual(fresh["metadata"], fresh2["metadata"])

    def test_vectors_are_float32(self):
        topo = service.get_topology_data(self.db, k=3)
        self.assertEqual(topo["vectors"].dtype, np.float32)

    def test_empty_corpus(self):
        invalidate_all()
        topo = service.get_topology_data(self.db, k=3, university="NAO EXISTE")
        self.assertEqual(topo["metadata"], [])
        self.assertEqual(topo["thresholds"], {})


class TestResolveVectorsAsArray(unittest.TestCase):
    def test_as_array_returns_float32_and_default_stays_list(self):
        seed_chroma("ai", "completo", {1: [0.5, 0.25, 0.125], 2: [1.0, 0.0, 0.0]})
        db = None
        as_arr = store.resolve_vectors(db, dataset="completo", engine="ai", publication_ids=[1, 2], as_array=True)
        as_list = store.resolve_vectors(db, dataset="completo", engine="ai", publication_ids=[1, 2])
        self.assertIsInstance(as_arr[1], np.ndarray)
        self.assertEqual(as_arr[1].dtype, np.float32)
        self.assertIsInstance(as_list[1], list)
        self.assertTrue(np.allclose(as_arr[1], as_list[1]))


class TestPrewarm(unittest.TestCase):
    def test_disabled_under_pytest(self):
        from backend import main

        # PYTEST_CURRENT_TEST está setado pelo pytest durante o teste
        self.assertFalse(main._topology_prewarm_enabled())
        with patch.object(main.threading, "Thread") as thread:
            main.warm_topology_cache_async()
        thread.assert_not_called()

    def test_enabled_starts_daemon_thread(self):
        from backend import main

        with patch.object(main, "_topology_prewarm_enabled", return_value=True), \
             patch.object(main.threading, "Thread") as thread:
            main.warm_topology_cache_async()
        thread.assert_called_once()
        self.assertTrue(thread.call_args.kwargs["daemon"])
        thread.return_value.start.assert_called_once()

    def test_run_warm_calls_default_combo_and_swallows_errors(self):
        from backend import main

        with patch.object(main.topology_service, "get_topology_data", side_effect=RuntimeError("boom")) as fn, \
             patch.object(main, "_warm_tematica_defaults") as tematica, \
             patch.object(main.connection, "SessionLocal") as sess:
            main._run_topology_warm()  # não propaga
        fn.assert_called_once_with(sess.return_value, **main.TOPOLOGY_WARM_DEFAULTS)
        tematica.assert_called_once_with(sess.return_value)  # falha da topologia não impede a Temática
        sess.return_value.rollback.assert_called_once()
        sess.return_value.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
