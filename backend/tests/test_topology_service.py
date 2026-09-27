import unittest
import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.models import (
    Base,
    University,
    PPG,
    Publication,
    PublicationEmbedding,
)
from backend.topology.service import (
    get_topology_summary,
    get_topology_data,
    get_topology_groups,
    get_topology_robustness,
)
from backend.tests.vectorstore.seed import seed_chroma


class TestTopologyService(unittest.TestCase):
    def setUp(self):
        # Em-memória SQLite
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

        # Seed de dados sintéticos
        uni1 = University(name="UNIVERSIDADE A", acronym="UNIA", region="SUL")
        uni2 = University(name="UNIVERSIDADE B", acronym="UNIB", region="SUDESTE")
        self.db.add_all([uni1, uni2])
        self.db.commit()

        ppg1 = PPG(nome_programa="PPG A", sigla="PPGA", nota_capes="5", university_id=uni1.id)
        ppg2 = PPG(nome_programa="PPG B", sigla="PPGB", nota_capes="6", university_id=uni2.id)
        self.db.add_all([ppg1, ppg2])
        self.db.commit()

        pub1 = Publication(titulo="Tese 1", autor="Autor 1", fonte_url="http://test.com/1", ppg_id=ppg1.id, ano=2021)
        pub2 = Publication(titulo="Tese 2", autor="Autor 2", fonte_url="http://test.com/2", ppg_id=ppg1.id, ano=2022)
        pub3 = Publication(titulo="Tese 3", autor="Autor 3", fonte_url="http://test.com/3", ppg_id=ppg2.id, ano=2023)
        pub4 = Publication(titulo="Tese 4", autor="Autor 4", fonte_url="http://test.com/4", ppg_id=ppg2.id, ano=2024)
        self.db.add_all([pub1, pub2, pub3, pub4])
        self.db.commit()

        # Adicionar embeddings sintéticos (3 dimensões) — vetores no Chroma.
        emb1 = PublicationEmbedding(
            publication_id=pub1.id,
            texto_concatenado="t1",
        )
        emb2 = PublicationEmbedding(
            publication_id=pub2.id,
            texto_concatenado="t2",
        )
        emb3 = PublicationEmbedding(
            publication_id=pub3.id,
            texto_concatenado="t3",
        )
        emb4 = PublicationEmbedding(
            publication_id=pub4.id,
            texto_concatenado="t4",
        )
        self.db.add_all([emb1, emb2, emb3, emb4])
        self.db.commit()
        seed_chroma(
            "ai",
            "completo",
            {
                pub1.id: [1.0, 0.0, 0.0],
                pub2.id: [0.9, 0.1, 0.0],
                pub3.id: [0.0, 1.0, 0.0],
                pub4.id: [0.1, 0.9, 0.0],
            },
        )

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_get_topology_summary(self):
        summary = get_topology_summary(self.db, engine="ai", dataset="completo", k=2)
        self.assertEqual(summary["total_documents"], 4)
        self.assertIn("field_density_mean", summary)
        self.assertIn("field_density_median", summary)
        self.assertIn("field_density_iqr", summary)
        self.assertIn("typology_distribution", summary)
        self.assertIn("similarity_histogram", summary)
        self.assertIsInstance(summary["similarity_histogram"], list)
        self.assertGreater(len(summary["similarity_histogram"]), 0)

    def test_get_topology_documents(self):
        topo_data = get_topology_data(self.db, engine="ai", dataset="completo", k=2)
        docs = topo_data["metadata"]
        self.assertEqual(len(docs), 4)
        item = docs[0]
        self.assertIn("centralidade_global", item)
        self.assertIn("integracao_ppg", item)
        self.assertIn("integracao_rg", item)
        self.assertIn("integracao_nc", item)
        self.assertIn("densidade_intergrupo_ppg", item)
        self.assertIn("tipologia_quadrante", item)

    def test_get_topology_groups(self):
        groups = get_topology_groups(self.db, group_by="ppg", engine="ai", dataset="completo", k=2)
        self.assertEqual(len(groups), 2)  # PPGA/UNIA e PPGB/UNIB
        self.assertIn("centralidade_media", groups[0])
        self.assertIn("quadrante_grupo_obs_global", groups[0])
        self.assertIn("coesao_interna", groups[0])
        self.assertIn("participacao_nucleo_global", groups[0])
        self.assertIn("participacao_periferia_global", groups[0])
        self.assertIn("participacao_intermediario_global", groups[0])

    def test_get_topology_robustness(self):
        robustness = get_topology_robustness(self.db, balance_by="ppg", engine="ai", dataset="completo", k=2)
        self.assertIn("spearman_rank_correlation", robustness)
        self.assertEqual(robustness["total_groups_analyzed"], 2)


if __name__ == "__main__":
    unittest.main()
