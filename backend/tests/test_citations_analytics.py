import unittest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.models import (
    Base, University, PPG, Publication, CitedReference, CanonicalAuthor, cited_reference_authors
)
from backend.utils import citation_network_service
from backend.database import crud


class TestCitationsAnalytics(unittest.TestCase):
    def setUp(self):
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

    def test_build_ppg_coupling_network(self):
        result = citation_network_service.build_citation_network(
            self.db, network_type="bibliographic_coupling_ppgs", jaccard_threshold=0.0
        )
        self.assertEqual(result["network_type"], "bibliographic_coupling_ppgs")

    def test_get_citations_analytics_summary(self):
        summary = crud.get_citations_analytics_summary(self.db)
        self.assertIn("total_references", summary)
        self.assertIn("citation_half_life", summary)
        self.assertGreaterEqual(summary["total_references"], 2)


if __name__ == "__main__":
    unittest.main()
