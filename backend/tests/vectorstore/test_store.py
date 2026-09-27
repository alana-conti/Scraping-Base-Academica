"""Testes do backend/vectorstore/store.py (dual-read Chroma/SQLite).

Usa ids altos (>= 900000) para nunca colidir com seeds de outros testes
(conftest isola o Chroma por sessão, mas os ids altos dão garantia extra).
"""

import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.models import (
    Base,
    PPG,
    Publication,
    PublicationEmbedding,
    University,
)
from backend.vectorstore import store
from backend.vectorstore.client import drop_collection


def _vec(n, seed=0.0):
    return [float((i % 97) / 97.0 + seed) for i in range(n)]


class TestStore(unittest.TestCase):
    IDS = [900001, 900002, 900003]

    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        uni = University(name="Uni Teste", acronym="UT", region="Sul")
        self.db.add(uni)
        self.db.flush()
        ppg = PPG(nome_programa="PPG Teste", sigla="PPGT", university_id=uni.id)
        self.db.add(ppg)
        self.db.flush()
        self.ppg_id = ppg.id
        for pid in self.IDS:
            self.db.add(
                Publication(
                    id=pid,
                    titulo=f"Titulo {pid}",
                    fonte_url=f"http://test/{pid}",
                    ppg_id=self.ppg_id,
                    tipo_documento="Dissertação",
                )
            )
            self.db.add(
                PublicationEmbedding(
                    publication_id=pid,
                    texto_concatenado=f"texto {pid}",
                )
            )
        self.db.commit()

    def tearDown(self):
        for e, d in [("ai", "completo"), ("tfidf", "completo")]:
            try:
                drop_collection(e, d)
            except Exception:
                pass
        self.db.close()
        self.engine.dispose()

    def test_upsert_fetch_roundtrip(self):
        vecs = {pid: _vec(300, seed=pid % 7) for pid in self.IDS}
        n = store.upsert_vectors("tfidf", "completo", vecs)
        self.assertEqual(n, len(self.IDS))
        got = store.fetch_vectors("tfidf", "completo", self.IDS)
        self.assertEqual(set(got), set(self.IDS))
        for pid in self.IDS:
            self.assertAlmostEqual(got[pid][0], vecs[pid][0], places=6)
            self.assertAlmostEqual(got[pid][-1], vecs[pid][-1], places=6)

    def test_dimension_mismatch_raises(self):
        with self.assertRaises(ValueError):
            store.upsert_vectors("tfidf", "completo", {self.IDS[0]: _vec(10)})

    def test_query_self_match(self):
        vecs = {pid: _vec(300, seed=pid % 5) for pid in self.IDS}
        store.upsert_vectors("tfidf", "completo", vecs)
        hits = store.query_similar("tfidf", "completo", vecs[self.IDS[0]], n_results=3)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["publication_id"], self.IDS[0])
        self.assertGreater(hits[0]["similarity"], 0.999)

    def test_resolve_empty_without_chroma(self):
        """Sem vetor no Chroma e sem coluna legada, resolve retorna vazio (sem erro)."""
        out = store.resolve_vectors(
            self.db, dataset="completo", engine="tfidf", publication_ids=self.IDS
        )
        self.assertEqual(out, {})

    def test_resolve_prefers_chroma(self):
        """Resolve lê do Chroma (fonte única pós-migração)."""
        pid = self.IDS[1]
        chroma_vec = _vec(300, seed=0.5)
        store.upsert_vectors("tfidf", "completo", {pid: chroma_vec})
        out = store.resolve_vectors(
            self.db, dataset="completo", engine="tfidf", publication_ids=[pid]
        )
        self.assertAlmostEqual(out[pid][0], chroma_vec[0], places=6)

    def test_save_embedding_dual_write(self):
        pid = self.IDS[2]
        row = (
            self.db.query(PublicationEmbedding)
            .filter(PublicationEmbedding.publication_id == pid)
            .one()
        )
        vec = _vec(3072)
        pub = self.db.query(Publication).filter(Publication.id == pid).one()
        wrote = store.save_embedding(
            "ai", "completo", pid, vec,
            document="doc", metadata=store.build_metadata(pub), db_record=row,
        )
        self.assertTrue(wrote)
        self.db.commit()
        # Coluna legada removida do schema: escrita vai só p/ o Chroma.
        self.assertFalse(hasattr(PublicationEmbedding, "embeddings_ia"))
        got = store.fetch_vectors("ai", "completo", [pid])
        self.assertIn(pid, got)
        self.assertEqual(len(got[pid]), 3072)
        self.assertIn(pid, store.existing_ids("ai", "completo"))

    def test_build_metadata_filters(self):
        pub = self.db.query(Publication).filter(Publication.id == self.IDS[0]).one()
        meta = store.build_metadata(pub)
        self.assertEqual(meta["universidade"], "Uni Teste")
        self.assertEqual(meta["ppg"], "PPG Teste")
        self.assertEqual(meta["tipo_documento"], "Dissertação")

    def test_empty_query_without_collection(self):
        self.assertEqual(
            store.query_similar("ai", "reduzido", _vec(3072), n_results=5), []
        )


if __name__ == "__main__":
    unittest.main()
