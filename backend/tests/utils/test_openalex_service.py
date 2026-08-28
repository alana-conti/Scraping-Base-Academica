import sys
import os
import json
import unittest
from unittest.mock import patch, MagicMock

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.database.models import Base, CanonicalAuthor, CitedReference, cited_reference_authors
from backend.utils import openalex_service, openalex_client


def _add_ref_with_pending(db, title, year, author_name, ordem=1, raw_text="raw"):
    """Helper: cria CitedReference + CanonicalAuthor pendente."""
    ca = db.query(CanonicalAuthor).filter(CanonicalAuthor.canonical_name == author_name.upper()).first()
    if not ca:
        ca = CanonicalAuthor(canonical_name=author_name.upper())
        db.add(ca)
        db.flush()
    ref = CitedReference(raw_text=raw_text, parsed_title=title, parsed_year=year)
    db.add(ref)
    db.flush()
    db.execute(
        cited_reference_authors.insert().values(
            cited_reference_id=ref.id, canonical_author_id=ca.id, ordem=ordem, validation_need=1
        )
    )
    db.commit()
    return ref, ca


class TestNormalizeAndMapping(unittest.TestCase):
    def test_normalize_title(self):
        self.assertEqual(openalex_client.normalize_title("Metodologia: A Systematic Review!"), "metodologia a systematic review")

    def test_map_abbrev_single_match(self):
        authorships = [
            {"display_name": "Alana Conti", "openalex_author_id": "https://openalex.org/A1", "position": "first"},
            {"display_name": "Joao Silva", "openalex_author_id": "https://openalex.org/A2", "position": "last"},
        ]
        hit = openalex_service.map_abbrev_to_authorship("CONTI, A.", authorships, ordem=1)
        self.assertEqual(hit["openalex_author_id"], "https://openalex.org/A1")

    def test_map_abbrev_ambiguous_none(self):
        authorships = [
            {"display_name": "Alana Conti", "openalex_author_id": "https://openalex.org/A1"},
            {"display_name": "Amanda Conti", "openalex_author_id": "https://openalex.org/A3"},
        ]
        # CONTI, A. casa com 2 -> ambíguo -> None
        hit = openalex_service.map_abbrev_to_authorship("CONTI, A.", authorships)
        self.assertIsNone(hit)

    def test_title_year_high(self):
        work = {"display_name": "Metodologia de Pesquisa", "publication_year": 2023}
        score, conf = openalex_service.title_year_match_score("Metodologia de Pesquisa", 2023, work)
        self.assertEqual(conf, "HIGH")
        self.assertEqual(score, 1.0)

    def test_title_year_mismatch_no_match(self):
        work = {"display_name": "Metodologia de Pesquisa", "publication_year": 2024}
        score, conf = openalex_service.title_year_match_score("Metodologia de Pesquisa", 2023, work)
        self.assertEqual(conf, "NO_MATCH")


class TestEvidenceForReference(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        # author canônico alvo que terá openalex_id no futuro (não usado aqui)
        self.alana = CanonicalAuthor(canonical_name="CONTI, ALANA", openalex_author_id="https://openalex.org/A1")
        self.db.add(self.alana)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    @patch("backend.utils.openalex_service.openalex_client.search_works_by_title_year")
    def test_high_anchor_maps_and_caches(self, mock_search):
        ref, prov = _add_ref_with_pending(self.db, "Metodologia de Pesquisa", 2023, "CONTI, A.", raw_text="CONTI, A. Metodologia...")
        mock_search.return_value = [
            {
                "openalex_id": "https://openalex.org/W1",
                "display_name": "Metodologia de Pesquisa",
                "publication_year": 2023,
                "authorships": [
                    {"display_name": "Alana Conti", "openalex_author_id": "https://openalex.org/A1", "position": "first"},
                    {"display_name": "Joao Silva", "openalex_author_id": "https://openalex.org/A2", "position": "last"},
                ],
            }
        ]
        ev = openalex_service.evidence_for_reference(self.db, ref.id, use_cache=False)
        self.assertEqual(ev["confidence"], "HIGH")
        self.assertEqual(ev["mapped_author"]["openalex_author_id"], "https://openalex.org/A1")
        # segunda chamada usa cache (sem chamar client)
        mock_search.reset_mock()
        ev2 = openalex_service.evidence_for_reference(self.db, ref.id, use_cache=True)
        self.assertTrue(ev2["cache_hit"])
        mock_search.assert_not_called()

    @patch("backend.utils.openalex_service.openalex_client.search_works_by_title_year")
    def test_low_no_expansion_when_title_fuzzy(self, mock_search):
        ref, prov = _add_ref_with_pending(self.db, "Metodologia de Pesquisa Avancada", 2023, "CONTI, A.")
        mock_search.return_value = [
            {"openalex_id": "https://openalex.org/W1", "display_name": "Metodologia de Pesquisa", "publication_year": 2023, "authorships": []}
        ]
        ev = openalex_service.evidence_for_reference(self.db, ref.id, use_cache=False)
        self.assertEqual(ev["confidence"], "NO_MATCH")


class TestExpansionForAnchor(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        self.alana = CanonicalAuthor(canonical_name="CONTI, ALANA", openalex_author_id="https://openalex.org/A1")
        self.db.add(self.alana)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    @patch("backend.utils.openalex_service.openalex_client.get_author_meta")
    @patch("backend.utils.openalex_service.openalex_client.get_author_works")
    @patch("backend.utils.openalex_service.openalex_client.search_works_by_title_year")
    def test_expansion_matches_title_year_in_author_works(self, mock_search, mock_works, mock_meta):
        # P1 âncora
        p1, prov1 = _add_ref_with_pending(self.db, "Metodologia de Pesquisa", 2023, "CONTI, A.", raw_text="p1")
        # P2 e P3 pendentes com títulos que estão na lista do autor A1 (todos >=10 chars para passar filtro HIGH)
        p2, prov2 = _add_ref_with_pending(self.db, "Foo Bar Research Study", 2021, "CONTI, A.", raw_text="p2")
        p3, prov3 = _add_ref_with_pending(self.db, "Outro Titulo Avancado", 2020, "CONTI, A.", raw_text="p3")
        # P4 não deve casar (título não está na lista)
        p4, prov4 = _add_ref_with_pending(self.db, "Nao Existe Este Titulo", 2019, "CONTI, A.", raw_text="p4")

        mock_search.return_value = [
            {
                "openalex_id": "https://openalex.org/W1",
                "display_name": "Metodologia de Pesquisa",
                "publication_year": 2023,
                "authorships": [
                    {"display_name": "Alana Conti", "openalex_author_id": "https://openalex.org/A1", "position": "first"},
                ],
            }
        ]
        mock_works.return_value = [
            {"openalex_id": "https://openalex.org/W1", "display_name": "Metodologia de Pesquisa", "publication_year": 2023, "authorships": [{"display_name": "Alana Conti", "openalex_author_id": "https://openalex.org/A1"}]},
            {"openalex_id": "https://openalex.org/W2", "display_name": "Foo Bar Research Study", "publication_year": 2021, "authorships": [{"display_name": "Alana Conti", "openalex_author_id": "https://openalex.org/A1"}]},
            {"openalex_id": "https://openalex.org/W3", "display_name": "Outro Titulo Avancado", "publication_year": 2020, "authorships": [{"display_name": "Alana Conti", "openalex_author_id": "https://openalex.org/A1"}]},
        ]
        mock_meta.return_value = {"openalex_author_id": "https://openalex.org/A1", "display_name": "Alana Conti", "orcid": None}

        res = openalex_service.expansion_for_anchor(self.db, p1.id, use_cache=False)
        self.assertEqual(res["openalex_author_id"], "https://openalex.org/A1")
        sugg_ids = {s["reference_id"] for s in res["suggestions"]}
        self.assertIn(p2.id, sugg_ids)
        self.assertIn(p3.id, sugg_ids)
        self.assertNotIn(p4.id, sugg_ids)
        # todos HIGH (título+ano exato)
        for s in res["suggestions"]:
            self.assertEqual(s["confidence"], "HIGH")

    @patch("backend.utils.openalex_service.openalex_client.get_author_works")
    @patch("backend.utils.openalex_service.openalex_client.search_works_by_title_year")
    def test_expansion_uses_author_cache_ttl(self, mock_search, mock_works):
        p1, _ = _add_ref_with_pending(self.db, "Metodologia de Pesquisa", 2023, "CONTI, A.")
        mock_search.return_value = [
            {"openalex_id": "https://openalex.org/W1", "display_name": "Metodologia de Pesquisa", "publication_year": 2023, "authorships": [{"display_name": "Alana Conti", "openalex_author_id": "https://openalex.org/A1"}]}
        ]
        mock_works.return_value = [
            {"openalex_id": "https://openalex.org/W1", "display_name": "Metodologia de Pesquisa", "publication_year": 2023, "authorships": [{"display_name": "Alana Conti", "openalex_author_id": "https://openalex.org/A1"}]},
        ]
        with patch("backend.utils.openalex_service.openalex_client.get_author_meta", return_value={"display_name": "Alana Conti", "orcid": None}):
            r1 = openalex_service.expansion_for_anchor(self.db, p1.id, use_cache=False)
            self.assertEqual(len(r1["suggestions"]), 0)  # só âncora

        # segunda expansão deve usar cache de author (não chama get_author_works)
        mock_works.reset_mock()
        mock_search.reset_mock()
        # adiciona P2 que casa
        p2, _ = _add_ref_with_pending(self.db, "Metodologia de Pesquisa", 2023, "CONTI, A.", raw_text="p2 dup")
        # mas P2 tem mesmo titulo+ano da âncora, não deve sugerir âncora, mas se houver outro título igual ao cache...
        # cria P2 com título que está no works cache (W1)
        # Como p1 já está em cache work, evidence_for_reference usará cache, e author_works também em cache
        r2 = openalex_service.expansion_for_anchor(self.db, p1.id, use_cache=True)
        mock_works.assert_not_called()

    def test_openalex_author_id_unique_nullable(self):
        # dois canônicos com NULL ok
        a = CanonicalAuthor(canonical_name="SILVA, JOAO")
        b = CanonicalAuthor(canonical_name="SILVA, MARIA")
        self.db.add_all([a, b])
        self.db.commit()
        self.assertIsNone(a.openalex_author_id)
        self.assertIsNone(b.openalex_author_id)
        # mesmo openalex_id em dois autores deve falhar (unique)
        c = CanonicalAuthor(canonical_name="OLIVEIRA, JOAO", openalex_author_id="https://openalex.org/A99")
        self.db.add(c)
        self.db.commit()
        d = CanonicalAuthor(canonical_name="OLIVEIRA, MARIA", openalex_author_id="https://openalex.org/A99")
        self.db.add(d)
        from sqlalchemy.exc import IntegrityError
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()


if __name__ == "__main__":
    unittest.main()
