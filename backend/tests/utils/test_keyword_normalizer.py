"""
Memoização e recarga do mapa em backend/utils/keyword_normalizer.py.
"""
import json
import os
import tempfile
import unittest
from unittest import mock

from backend.utils import keyword_normalizer
from backend.utils.keyword_normalizer import KeywordNormalizer


class TestNormalizeMemo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "mapping.json")
        self._write_mapping({})
        self.norm = KeywordNormalizer(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_mapping(self, mapping, mtime=None):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(mapping, f)
        if mtime is not None:
            os.utime(self.path, (mtime, mtime))

    def test_resultado_igual_com_e_sem_cache(self):
        primeira = self.norm.normalize("Políticas Públicas")
        segunda = self.norm.normalize("Políticas Públicas")
        self.assertEqual(primeira, segunda)
        self.assertEqual(primeira, self.norm._normalize("Políticas Públicas"))

    def test_segunda_chamada_nao_recalcula(self):
        self.norm.normalize("Desastres")
        with mock.patch.object(self.norm, "_normalize", side_effect=AssertionError) as m:
            self.norm.normalize("Desastres")
            m.assert_not_called()

    def test_return_info_nao_usa_cache_e_traz_logs(self):
        self.norm.normalize("Desastres")
        final, logs = self.norm.normalize("Desastres", return_info=True)
        self.assertEqual(final, "desastre")
        self.assertTrue(logs)

    def test_vazio_retorna_vazio(self):
        self.assertEqual(self.norm.normalize(""), "")
        self.assertEqual(self.norm.normalize(None), "")

    def test_mudanca_do_mapa_invalida_cache(self):
        self.assertEqual(self.norm.normalize("Saúde"), "saúde")
        base = self.norm._last_mapping_timestamp
        self._write_mapping({"saúde": "saude coletiva"}, mtime=base + 10)
        # Força a conferência do mtime (o intervalo é throttled)
        self.norm._last_mapping_check = 0.0
        self.assertEqual(self.norm.normalize("Saúde"), "saude coletiva")

    def test_mtime_nao_e_conferido_a_cada_palavra(self):
        self.norm.reload_mapping()  # zera o relógio da última conferência
        with mock.patch.object(keyword_normalizer.os.path, "getmtime") as getmtime:
            for i in range(50):
                self.norm.normalize(f"palavra {i}")
            getmtime.assert_not_called()

    def test_cache_tem_limite(self):
        with mock.patch.object(keyword_normalizer, "MAX_NORMALIZE_CACHE", 3):
            for i in range(10):
                self.norm.normalize(f"termo {i}")
            self.assertLessEqual(len(self.norm._normalize_cache), 3)


if __name__ == "__main__":
    unittest.main()
