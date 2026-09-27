"""
Cobre backend/topology/cache_lookup.py: get_cached_ipg_map (lookup por página),
fallback de pubs novas via centroide armazenado, zonas via p20/p80 do run e
seleção do run pelos parâmetros (engine, dataset, k, threshold_method, balance_by).
"""
import json
import unittest
from unittest.mock import patch

import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.models import (
    Base,
    Publication,
    PublicationEmbedding,
)
from backend.main import get_ipg_map
from backend.topology.cache_builder import build_single_run, latest_run
from backend.topology.cache_lookup import get_cached_ipg_map, zona_for_ipg
from backend.utils.cache import invalidate_all, topology_cache

from backend.tests.topology.helpers import seed_db
from backend.tests.vectorstore.seed import seed_chroma


class TestCacheLookup(unittest.TestCase):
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

    def test_lookup_matches_pipeline(self):
        """Lookup pós-run deve devolver os mesmos IPGs do pipeline."""
        before = get_ipg_map(self.db)
        build_single_run(self.db, engine="ai", dataset="completo")
        ids = [p.id for p in self.pubs[:3]]
        after = get_cached_ipg_map(self.db, ids)
        self.assertEqual(set(after.keys()), set(ids))
        for pid in ids:
            self.assertAlmostEqual(after[pid], before[pid], places=5)

    def test_fallback_for_new_publication(self):
        """Pub com embedding novo após o run recebe IPG = cosseno vs centroide."""
        build_single_run(self.db, engine="ai", dataset="completo")
        run = latest_run(self.db, "ai", "completo", 10, "mean")
        new_pub = Publication(
            titulo="Pub Nova",
            autor="Nova",
            fonte_url="http://test.com/cache/nova",
            ppg_id=self.pubs[0].ppg_id,
            ano=2024,
            tipo_documento="Dissertação",
        )
        self.db.add(new_pub)
        self.db.flush()
        vec = [0.9, 0.1, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]
        self.db.add(
            PublicationEmbedding(
                publication_id=new_pub.id,
                texto_concatenado="nova",
            )
        )
        self.db.commit()
        seed_chroma("ai", "completo", {new_pub.id: vec})

        m = get_ipg_map(self.db, [new_pub.id])
        self.assertIn(new_pub.id, m)
        centroid = np.asarray(json.loads(run.global_centroid))
        v = np.asarray(vec)
        expected = float(np.dot(v, centroid) / (np.linalg.norm(v) * np.linalg.norm(centroid)))
        self.assertAlmostEqual(m[new_pub.id], round(expected, 6), places=5)

    def test_zona_for_ipg_cutoffs(self):
        """Zonas seguem os mesmos cortes do pipeline (>=p80 núcleo, <p20 periferia)."""
        self.assertEqual(zona_for_ipg(0.99, 0.5, 0.8), "nucleo")
        self.assertEqual(zona_for_ipg(0.8, 0.5, 0.8), "nucleo")
        self.assertEqual(zona_for_ipg(0.6, 0.5, 0.8), "intermediario")
        self.assertEqual(zona_for_ipg(0.49, 0.5, 0.8), "periferia")
        self.assertEqual(zona_for_ipg(0.6, None, None), "intermediario")


class TestCachedIpgRunSelection(unittest.TestCase):
    """Lookup deve escolher o run pela tupla (engine, dataset, k, método, balance_by)."""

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

    def test_lookup_uses_run_without_legacy(self):
        """Com run para os params, o pipeline legado não deve ser chamado."""
        build_single_run(self.db, engine="ai", dataset="completo", k=10)
        ids = [p.id for p in self.pubs[:2]]
        with patch(
            "backend.topology.cache_lookup.get_topology_data",
            side_effect=AssertionError("pipeline legado não deveria rodar"),
        ):
            m = get_cached_ipg_map(self.db, ids, k=10)
        self.assertEqual(set(m.keys()), set(ids))

    def test_lookup_falls_back_to_legacy_without_run(self):
        """Sem run para o k pedido, deve cair no pipeline legado."""
        build_single_run(self.db, engine="ai", dataset="completo", k=10)
        wanted = [self.pubs[0].id]
        fake = {"metadata": [{"id": wanted[0], "ipg": 0.5}]}
        with patch(
            "backend.topology.cache_lookup.get_topology_data", return_value=fake
        ) as mock_legacy:
            m = get_cached_ipg_map(self.db, wanted, k=7)
        mock_legacy.assert_called_once()
        _, kwargs = mock_legacy.call_args
        self.assertEqual(kwargs.get("k"), 7)
        self.assertEqual(m, {wanted[0]: 0.5})

    def test_lookup_balance_by_matches_null_runs(self):
        """Backfill só produz runs sem balanceamento; balance_by setado cai no legado."""
        build_single_run(self.db, engine="ai", dataset="completo")
        ids = [p.id for p in self.pubs[:2]]
        with patch(
            "backend.topology.cache_lookup.get_topology_data",
            side_effect=AssertionError("pipeline legado não deveria rodar"),
        ):
            m = get_cached_ipg_map(self.db, ids, balance_by=None)
        self.assertEqual(set(m.keys()), set(ids))

        fake = {"metadata": [{"id": ids[0], "ipg": 0.25}]}
        with patch(
            "backend.topology.cache_lookup.get_topology_data", return_value=fake
        ) as mock_legacy:
            m2 = get_cached_ipg_map(self.db, [ids[0]], balance_by="ppg")
        mock_legacy.assert_called_once()
        self.assertEqual(m2, {ids[0]: 0.25})

    def test_get_ipg_map_forwards_params(self):
        """main.get_ipg_map deve repassar engine/dataset/k/método/balance ao lookup."""
        with patch(
            "backend.topology.cache_lookup.get_cached_ipg_map", return_value={}
        ) as mock_lookup:
            get_ipg_map(
                self.db,
                [1, 2],
                engine="tfidf",
                dataset="completo",
                k=5,
                threshold_method="median",
                balance_by="ppg",
            )
        mock_lookup.assert_called_once_with(
            self.db,
            [1, 2],
            engine="tfidf",
            dataset="completo",
            k=5,
            threshold_method="median",
            balance_by="ppg",
        )


if __name__ == "__main__":
    unittest.main()
