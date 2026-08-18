import unittest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.models import (
    Base, University, PPG, Publication, CitedReference, CanonicalAuthor,
    cited_reference_authors, publication_cited_references,
)
from backend.utils import citation_network_service
from backend.database import crud


class TestCitationsAnalytics(unittest.TestCase):
    def setUp(self):
        citation_network_service.invalidate_citation_network_cache()
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

        # Seed initial data
        uni = University(name="Universidade Federal Exemplo", acronym="UFE", region="SUDESTE")
        self.db.add(uni)
        self.db.flush()

        ppg = PPG(nome_programa="Programa de Pós-Graduação em Ciência", sigla="PPGC", university_id=uni.id)
        self.db.add(ppg)
        self.db.flush()

        # Publication 1
        pub1 = Publication(
            titulo="Algoritmos de NLP em Repositórios Acadêmicos",
            autor="SILVA, João",
            fonte_url="http://example.com/pub1",
            ano=2024,
            ppg_id=ppg.id,
            status="REFERENCES_COMPLETED"
        )
        # Publication 2
        pub2 = Publication(
            titulo="Redes de Citação e Cientometria",
            autor="SANTOS, Maria",
            fonte_url="http://example.com/pub2",
            ano=2023,
            ppg_id=ppg.id,
            status="REFERENCES_COMPLETED"
        )
        self.db.add_all([pub1, pub2])
        self.db.flush()

        # Cited References
        ref1 = CitedReference(
            publication_id=pub1.id,
            raw_text="CONTI, A. Citações e Grafos. 2018.",
            parsed_title="Citações e Grafos",
            parsed_year=2018,
            publication_type="Artigo de Periódico",
            university="UFE"
        )
        # Internal citation reference: pub1 cites pub2
        ref2 = CitedReference(
            publication_id=pub1.id,
            raw_text="SANTOS, M. Redes de Citação e Cientometria. 2023.",
            parsed_title="Redes de Citação e Cientometria",
            parsed_year=2023,
            publication_type="Dissertação/Tese",
            university="UFE"
        )
        self.db.add_all([ref1, ref2])
        self.db.flush()

        author1 = CanonicalAuthor(canonical_name="CONTI, Alana")
        self.db.add(author1)
        self.db.flush()

        # Link author to ref1
        self.db.execute(
            cited_reference_authors.insert().values(
                cited_reference_id=ref1.id,
                canonical_author_id=author1.id,
                ordem=1,
                validation_need=0
            )
        )
        self.db.commit()

    def tearDown(self):
        citation_network_service.invalidate_citation_network_cache()
        self.db.close()
        self.engine.dispose()

    def test_build_bipartite_network(self):
        result = citation_network_service.build_citation_network(
            self.db, network_type="publication_reference_bipartite", limit_nodes=100
        )
        self.assertEqual(result["network_type"], "publication_reference_bipartite")
        self.assertGreaterEqual(len(result["nodes"]), 2)
        # Verify internal citation tag
        internal_links = [l for l in result["links"] if l["type"] == "internal_citation"]
        self.assertGreaterEqual(len(internal_links), 1)

    def test_build_co_citation_authors_network(self):
        result = citation_network_service.build_citation_network(
            self.db, network_type="co_citation_authors", limit_nodes=100
        )
        self.assertEqual(result["network_type"], "co_citation_authors")
        self.assertEqual(result["community_metadata"]["algorithm"], "louvain")
        self.assertEqual(result["community_metadata"]["seed"], 42)

    def test_build_ppg_coupling_network(self):
        result = citation_network_service.build_citation_network(
            self.db, network_type="bibliographic_coupling_ppgs", jaccard_threshold=0.0
        )
        self.assertEqual(result["network_type"], "bibliographic_coupling_ppgs")

    def test_get_citations_analytics_summary(self):
        summary = crud.get_citations_analytics_summary(self.db)
        self.assertIn("total_references", summary)
        self.assertIn("total_citing_publications", summary)
        self.assertIn("citation_age", summary)
        self.assertGreaterEqual(summary["total_references"], 2)
        self.assertEqual(summary["total_citing_publications"], 1)

    def test_shared_reference_is_counted_for_each_citing_publication(self):
        """Uma referência deduplicada precisa manter todas as ocorrências N:M."""
        pub1, pub2 = self.db.query(Publication).order_by(Publication.id).all()
        ref1, ref2 = self.db.query(CitedReference).order_by(CitedReference.id).all()

        self.db.execute(
            publication_cited_references.insert(),
            [
                {"publication_id": pub1.id, "cited_reference_id": ref1.id},
                {"publication_id": pub2.id, "cited_reference_id": ref1.id},
                {"publication_id": pub1.id, "cited_reference_id": ref2.id},
            ],
        )
        self.db.commit()

        summary = crud.get_citations_analytics_summary(self.db)
        self.assertEqual(summary["total_references"], 3)
        self.assertEqual(summary["total_citing_publications"], 2)

        network = citation_network_service.build_citation_network(
            self.db, network_type="co_citation_authors", limit_nodes=100
        )
        author_node = next(node for node in network["nodes"] if node["name"] == "CONTI, Alana")
        self.assertEqual(author_node["citations"], 2)

    def test_overview_mode_returns_all_authors_with_pruned_edges(self):
        ref1 = self.db.query(CitedReference).order_by(CitedReference.id).first()
        second_author = CanonicalAuthor(canonical_name="SOUZA, Bruno")
        self.db.add(second_author)
        self.db.flush()
        self.db.execute(
            cited_reference_authors.insert().values(
                cited_reference_id=ref1.id,
                canonical_author_id=second_author.id,
                ordem=2,
                validation_need=0,
            )
        )
        self.db.commit()

        result = citation_network_service.build_citation_network(
            self.db,
            network_type="co_citation_authors",
            limit_nodes=9999,
            min_co_citation=2,
        )

        self.assertEqual(result["performance_mode"], "overview")
        self.assertEqual(result["min_co_citation"], 2)
        self.assertEqual(len(result["nodes"]), 2)
        self.assertEqual(result["links"], [])

    def test_overview_mode_returns_all_works_with_pruned_edges(self):
        result = citation_network_service.build_citation_network(
            self.db,
            network_type="co_citation_works",
            limit_nodes=9999,
            min_co_citation=2,
        )

        self.assertEqual(result["performance_mode"], "overview")
        self.assertEqual(result["min_co_citation"], 2)
        self.assertEqual(len(result["nodes"]), 2)
        self.assertEqual(result["links"], [])
        self.assertIn("x", result["nodes"][0])
        colors_by_type = {node["pub_type"]: node["color"] for node in result["nodes"]}
        self.assertEqual(colors_by_type["Artigo de Periódico"], "#3b82f6")
        self.assertEqual(colors_by_type["Dissertação/Tese"], "#14b8a6")


if __name__ == "__main__":
    unittest.main()
