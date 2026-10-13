"""Testes do backend/vectorstore/client.py (singleton + reset)."""

import unittest
from unittest import mock

from backend.vectorstore import client as client_mod


class TestResetClient(unittest.TestCase):
    def setUp(self):
        client_mod.reset_client()

    def tearDown(self):
        client_mod.reset_client()

    def test_get_client_reuses_singleton_per_path(self):
        with mock.patch("chromadb.PersistentClient") as cls:
            c1 = client_mod.get_client(path="/tmp/chroma-a")
            c2 = client_mod.get_client(path="/tmp/chroma-a")
            self.assertIs(c1, c2)
            cls.assert_called_once_with(path="/tmp/chroma-a")

    def test_reset_closes_previous_client(self):
        with mock.patch("chromadb.PersistentClient") as cls:
            c1 = client_mod.get_client(path="/tmp/chroma-a")
            client_mod.reset_client()
            c1.close.assert_called_once_with()
            self.assertIsNone(client_mod._client)

    def test_get_after_reset_creates_new_client(self):
        with mock.patch("chromadb.PersistentClient") as cls:
            cls.side_effect = [mock.MagicMock(), mock.MagicMock()]
            c1 = client_mod.get_client(path="/tmp/chroma-a")
            client_mod.reset_client()
            c2 = client_mod.get_client(path="/tmp/chroma-a")
            self.assertIsNot(c1, c2)
            self.assertEqual(cls.call_count, 2)


if __name__ == "__main__":
    unittest.main()
