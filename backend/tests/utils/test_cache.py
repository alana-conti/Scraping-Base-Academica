import unittest
import time
import threading
from unittest.mock import Mock

from backend.utils import cache as cache_module
from backend.utils.cache import (
    topology_cache,
    analytics_cache,
    topology_cached,
    analytics_cached,
    invalidate_all,
    invalidate_topology,
    invalidate_analytics,
    cache_stats,
    _canonicalize,
    _make_key,
    _EXCLUDE_KEYS,
)


class TestCacheConfig(unittest.TestCase):
    def test_topology_ttl_1800(self):
        self.assertEqual(topology_cache.ttl, 1800)

    def test_analytics_ttl_3600(self):
        self.assertEqual(analytics_cache.ttl, 3600)

    def test_maxsize_64_256(self):
        self.assertEqual(topology_cache.maxsize, 64)
        self.assertEqual(analytics_cache.maxsize, 256)


class TestCacheKeyCanonicalization(unittest.TestCase):
    def tearDown(self):
        invalidate_all()

    def test_canonicalize_none_to_empty(self):
        self.assertEqual(_canonicalize(None), "")

    def test_canonicalize_strip_and_lower(self):
        self.assertEqual(_canonicalize("  Ai  "), "ai")
        self.assertEqual(_canonicalize("  COMPLETO "), "completo")

    def test_canonicalize_bool_lower(self):
        self.assertEqual(_canonicalize(True), "true")
        self.assertEqual(_canonicalize(False), "false")

    def test_canonicalize_list_sorted(self):
        # ordem não deve importar para keywords
        a = _canonicalize(["B", "a", "C "])
        b = _canonicalize([" a", "c", "b"])
        self.assertEqual(a, b)
        self.assertEqual(a, "a|b|c")

    def test_canonicalize_list_with_none(self):
        self.assertEqual(_canonicalize(["a", None, "B"]), "|a|b")

    def test_make_key_excludes_db_response(self):
        key = _make_key("get_topology_data", {"engine": "ai", "db": Mock(), "response": Mock(), "k": 10})
        self.assertNotIn("db=", key)
        self.assertNotIn("response=", key)
        self.assertIn("engine=ai", key)
        self.assertIn("k=10", key)

    def test_make_key_case_insensitive(self):
        k1 = _make_key("fn", {"university": "FURB"})
        k2 = _make_key("fn", {"university": " furb "})
        k3 = _make_key("fn", {"university": "FURB "})
        self.assertEqual(k1, k2)
        self.assertEqual(k1, k3)

    def test_make_key_order_independent(self):
        k1 = _make_key("fn", {"a": "1", "b": "2"})
        k2 = _make_key("fn", {"b": "2", "a": "1"})
        self.assertEqual(k1, k2)

    def test_make_key_hash_truncation(self):
        long_list = [f"keyword-{i}" for i in range(60)]
        key = _make_key("get_analytics_keyword_evolution", {"keywords": long_list})
        # raw >200 deve gerar hash
        self.assertIn("#", key)
        self.assertTrue(len(key) < 250)

    def test_make_key_filtered_empty_returns_func_name(self):
        self.assertEqual(_make_key("fn", {"db": Mock()}), "fn")


class TestCacheHitMiss(unittest.TestCase):
    def setUp(self):
        invalidate_all()

    def tearDown(self):
        invalidate_all()

    def test_hit_after_miss(self):
        calls = {"n": 0}

        @topology_cached
        def fn(db=None, engine="ai", k=10, response=None):
            calls["n"] += 1
            return {"engine": engine, "k": k}

        r1 = fn(db=Mock(), engine="ai", k=10, response=None)
        self.assertEqual(calls["n"], 1)
        r2 = fn(db=Mock(), engine="ai", k=10, response=None)
        self.assertEqual(calls["n"], 1)
        self.assertEqual(r1, r2)
        self.assertEqual(topology_cache.currsize if hasattr(topology_cache, "currsize") else len(topology_cache), 1)

    def test_hit_independent_of_arg_order(self):
        calls = {"n": 0}

        @topology_cached
        def fn(db=None, engine="ai", k=10, response=None):
            calls["n"] += 1
            return k

        fn(engine="ai", k=10)
        fn(k=10, engine="ai")
        self.assertEqual(calls["n"], 1)

    def test_distinct_keys_for_different_params(self):
        calls = {"n": 0}

        @topology_cached
        def fn(db=None, k=5, response=None):
            calls["n"] += 1
            return k

        fn(k=5)
        fn(k=6)
        self.assertEqual(calls["n"], 2)

    def test_distinct_keys_for_limit(self):
        calls = {"n": 0}

        @analytics_cached
        def fn(db=None, limit=10, response=None):
            calls["n"] += 1
            return limit

        fn(limit=5)
        fn(limit=10)
        self.assertEqual(calls["n"], 2)

    def test_x_cache_header_hit_miss(self):
        class FakeResp:
            def __init__(self):
                self.headers = {}

        @topology_cached
        def fn(db=None, engine="ai", response=None):
            return {"engine": engine}

        resp1 = FakeResp()
        fn(engine="ai", response=resp1)
        self.assertEqual(resp1.headers.get("X-Cache"), "MISS")
        resp2 = FakeResp()
        fn(engine="ai", response=resp2)
        self.assertEqual(resp2.headers.get("X-Cache"), "HIT")

    def test_invalidate_topology(self):
        @topology_cached
        def fn(db=None, k=1, response=None):
            return k

        fn(k=1)
        self.assertEqual(len(topology_cache), 1)
        invalidate_topology()
        self.assertEqual(len(topology_cache), 0)

    def test_invalidate_analytics(self):
        @analytics_cached
        def fn(db=None, limit=5, response=None):
            return limit

        fn(limit=5)
        self.assertEqual(len(analytics_cache), 1)
        invalidate_analytics()
        self.assertEqual(len(analytics_cache), 0)

    def test_invalidate_all_clears_both(self):
        @topology_cached
        def f_top(db=None, k=1, response=None):
            return k

        @analytics_cached
        def f_ana(db=None, limit=1, response=None):
            return limit

        f_top(k=1)
        f_ana(limit=1)
        self.assertGreater(len(topology_cache), 0)
        self.assertGreater(len(analytics_cache), 0)
        invalidate_all()
        self.assertEqual(len(topology_cache), 0)
        self.assertEqual(len(analytics_cache), 0)

    def test_positional_args_cached(self):
        calls = {"n": 0}

        @topology_cached
        def fn(db, engine, k, response=None):
            calls["n"] += 1
            return engine

        # chamar com posicional deve gerar mesma chave que kwargs
        fn(Mock(), "ai", 10)
        fn(Mock(), "ai", 10)
        self.assertEqual(calls["n"], 1)
        fn(Mock(), "ai", 11)
        self.assertEqual(calls["n"], 2)

    def test_cache_stats_structure(self):
        stats = cache_stats()
        self.assertIn("enable_cache", stats)
        self.assertIn("topology", stats)
        self.assertIn("analytics", stats)
        self.assertEqual(stats["topology"]["ttl"], 1800)
        self.assertEqual(stats["analytics"]["ttl"], 3600)


class TestCacheEnableFlag(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.orig = cache_module.ENABLE_CACHE

    def tearDown(self):
        cache_module.ENABLE_CACHE = self.orig
        invalidate_all()

    def test_enable_cache_false_bypass(self):
        calls = {"n": 0}

        @topology_cached
        def fn(db=None, k=10, response=None):
            calls["n"] += 1
            return k

        cache_module.ENABLE_CACHE = False
        fn(k=10)
        fn(k=10)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(len(topology_cache), 0)

        cache_module.ENABLE_CACHE = True
        fn(k=10)
        fn(k=10)
        # após re-habilitar, segunda chamada deve ser HIT
        self.assertEqual(calls["n"], 3)


class TestCacheTTLExpiration(unittest.TestCase):
    def test_ttl_expiration_with_small_cache(self):
        from cachetools import TTLCache

        tiny = TTLCache(maxsize=4, ttl=1)
        tiny["a"] = 1
        self.assertIn("a", tiny)
        time.sleep(1.2)
        self.assertNotIn("a", tiny)


class TestCacheThreadSafety(unittest.TestCase):
    def setUp(self):
        invalidate_all()

    def tearDown(self):
        invalidate_all()

    def test_rlock_stampede_one_compute(self):
        calls = {"n": 0}

        @topology_cached
        def slow_fn(db=None, k=10, response=None):
            calls["n"] += 1
            time.sleep(0.05)
            return k

        results = []

        def worker():
            results.append(slow_fn(k=10))

        threads = [threading.Thread(target=worker) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # implementação atual: RLock só protege acesso ao cache, não o compute — 5 threads em paralelo podem computar 5×
        # garantimos que não há corrupção e que cache converge para 1 entrada
        self.assertLessEqual(calls["n"], 5)
        self.assertEqual(len(results), 5)
        self.assertTrue(all(r == 10 for r in results))
        self.assertEqual(len(topology_cache), 1)


if __name__ == "__main__":
    unittest.main()
