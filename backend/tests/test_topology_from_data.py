import unittest
import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.models import Base, University, PPG, Publication, PublicationEmbedding, PublicationEmbeddingReduzido
from backend.tests.vectorstore.seed import seed_chroma
from backend.topology.service import (
    get_topology_data,
    get_topology_summary,
    get_topology_summary_from_data,
    get_topology_groups,
    get_topology_groups_from_data,
    get_topology_robustness,
    get_topology_robustness_from_data,
    get_topology_robustness_multicriteria,
    get_topology_robustness_multicriteria_from_data,
)
from backend.utils.cache import invalidate_all


def seed_db(db):
    uni1 = University(name="UNIVERSIDADE A", acronym="UNIA", region="SUL")
    uni2 = University(name="UNIVERSIDADE B", acronym="UNIB", region="SUDESTE")
    db.add_all([uni1, uni2])
    db.commit()
    ppg1 = PPG(nome_programa="PPG A", sigla="PPGA", nota_capes="5", university_id=uni1.id)
    ppg2 = PPG(nome_programa="PPG B", sigla="PPGB", nota_capes="6", university_id=uni2.id)
    db.add_all([ppg1, ppg2])
    db.commit()
    pub1 = Publication(titulo="Tese 1", autor="Autor 1", fonte_url="http://test.com/1", ppg_id=ppg1.id, ano=2021)
    pub2 = Publication(titulo="Tese 2", autor="Autor 2", fonte_url="http://test.com/2", ppg_id=ppg1.id, ano=2022)
    pub3 = Publication(titulo="Tese 3", autor="Autor 3", fonte_url="http://test.com/3", ppg_id=ppg2.id, ano=2023)
    pub4 = Publication(titulo="Tese 4", autor="Autor 4", fonte_url="http://test.com/4", ppg_id=ppg2.id, ano=2024)
    db.add_all([pub1, pub2, pub3, pub4])
    db.commit()
    # embeddings 3 dims + tfidf para engine variação + coordenadas para thematic-data
    chroma_vecs = {}
    for pub, vec in [
        (pub1, [1.0, 0.0, 0.0]),
        (pub2, [0.9, 0.1, 0.0]),
        (pub3, [0.0, 1.0, 0.0]),
        (pub4, [0.1, 0.9, 0.0]),
    ]:
        emb = PublicationEmbedding(
            publication_id=pub.id,
            texto_concatenado="t",
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_embeddings_ia=json.dumps([0.1, 0.2, 0.3]),
        )
        db.add(emb)
        # também popula reduzido para dataset=pares/reduzido
        emb_r = PublicationEmbeddingReduzido(
            publication_id=pub.id,
            texto_concatenado="t",
            coordenadas_tf_idf=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_tf_idf_2gram=json.dumps([0.1, 0.2, 0.3]),
            coordenadas_embeddings_ia=json.dumps([0.1, 0.2, 0.3]),
        )
        # evitar duplicar se já existe (id único) — usa publication_id como chave, mas Reduzido tem tabela separada
        db.add(emb_r)
        chroma_vecs[pub.id] = vec
    db.commit()
    # Vetores densos vivem no Chroma (fora do SQLite).
    seed_chroma("ai", "completo", chroma_vecs)
    seed_chroma("tfidf", "completo", chroma_vecs)
    seed_chroma("ai", "reduzido", chroma_vecs)
    seed_chroma("tfidf", "reduzido", chroma_vecs)
    seed_chroma("tfidf", "pares", chroma_vecs)
    return {"uni1": uni1, "ppg1": ppg1, "uni2": uni2, "ppg2": ppg2}


class TestTopologySummaryFromData(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_db(self.db)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_summary_from_data_equals_wrapper(self):
        topo = get_topology_data(self.db, engine="ai", dataset="completo", k=2, threshold_method="mean")
        summary_wrapper = get_topology_summary(self.db, engine="ai", dataset="completo", k=2, threshold_method="mean")
        summary_helper = get_topology_summary_from_data(topo, engine="ai", dataset="completo", k=2, threshold_method="mean")
        self.assertEqual(summary_wrapper, summary_helper)

    def test_summary_threshold_median_vs_mean(self):
        topo_mean = get_topology_data(self.db, engine="ai", dataset="completo", k=2, threshold_method="mean")
        topo_median = get_topology_data(self.db, engine="ai", dataset="completo", k=2, threshold_method="median")
        summary_mean = get_topology_summary_from_data(topo_mean, threshold_method="mean")
        summary_median = get_topology_summary_from_data(topo_median, threshold_method="median")
        # thresholds devem diferir (mean vs median)
        self.assertNotEqual(summary_mean["thresholds"], summary_median["thresholds"])

    def test_summary_empty_corpus(self):
        # DB vazio
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine)
        db = Session()
        topo = get_topology_data(db, engine="ai", dataset="completo", k=2)
        summary = get_topology_summary_from_data(topo)
        self.assertEqual(summary["total_documents"], 0)
        self.assertEqual(summary["typology_counts"], {})
        db.close()
        engine.dispose()

    def test_summary_filtered_university_ppg(self):
        topo = get_topology_data(self.db, engine="ai", dataset="completo", k=2, university="UNIVERSIDADE A", ppg="PPG A")
        summary = get_topology_summary_from_data(topo, engine="ai", dataset="completo", k=2, threshold_method="mean")
        # filtrado: só 2 docs de PPGA/UNIA
        self.assertEqual(summary["total_documents"], 2)
        wrapper = get_topology_summary(self.db, engine="ai", dataset="completo", k=2, university="UNIVERSIDADE A", ppg="PPG A")
        self.assertEqual(summary, wrapper)


class TestTopologyGroupsFromData(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_db(self.db)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_groups_ppg_equals_wrapper(self):
        topo = get_topology_data(self.db, engine="ai", dataset="completo", k=2, threshold_method="mean")
        wrapper = get_topology_groups(self.db, group_by="ppg", engine="ai", dataset="completo", k=2, threshold_method="mean")
        helper = get_topology_groups_from_data(topo, group_by="ppg", threshold_method="mean")
        self.assertEqual(wrapper, helper)

    def test_groups_regiao_equals_wrapper(self):
        topo = get_topology_data(self.db, k=2)
        wrapper = get_topology_groups(self.db, group_by="regiao", k=2)
        helper = get_topology_groups_from_data(topo, group_by="regiao")
        self.assertEqual(wrapper, helper)
        self.assertEqual(len(helper), 2)  # SUL e SUDESTE

    def test_groups_nota_equals_wrapper(self):
        topo = get_topology_data(self.db, k=2)
        wrapper = get_topology_groups(self.db, group_by="nota", k=2)
        helper = get_topology_groups_from_data(topo, group_by="nota")
        self.assertEqual(wrapper, helper)
        self.assertEqual(len(helper), 2)  # Nota 5 e 6

    def test_groups_median_vs_mean_quadrants(self):
        topo = get_topology_data(self.db, k=2, threshold_method="median")
        groups_median = get_topology_groups_from_data(topo, group_by="ppg", threshold_method="median")
        topo2 = get_topology_data(self.db, k=2, threshold_method="mean")
        groups_mean = get_topology_groups_from_data(topo2, group_by="ppg", threshold_method="mean")
        # quadrantes podem diferir por método, mas estrutura igual
        self.assertEqual(len(groups_median), len(groups_mean))
        self.assertIn("quadrante_grupo", groups_median[0])

    def test_groups_empty_corpus(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine)
        db = Session()
        topo = get_topology_data(db, k=2)
        groups = get_topology_groups_from_data(topo, group_by="ppg")
        self.assertEqual(groups, [])
        db.close()
        engine.dispose()


class TestTopologyRobustnessFromData(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_db(self.db)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_robustness_ppg_equals_wrapper(self):
        topo = get_topology_data(self.db, k=2)
        wrapper = get_topology_robustness(self.db, balance_by="ppg", k=2)
        helper = get_topology_robustness_from_data(topo, balance_by="ppg")
        self.assertEqual(wrapper, helper)

    def test_robustness_regiao_nota_equals_wrapper(self):
        topo = get_topology_data(self.db, k=2)
        for bal in ["regiao", "nota"]:
            wrapper = get_topology_robustness(self.db, balance_by=bal, k=2)
            helper = get_topology_robustness_from_data(topo, balance_by=bal)
            self.assertEqual(wrapper, helper)

    def test_robustness_empty_corpus(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine)
        db = Session()
        topo = get_topology_data(db, k=2)
        rob = get_topology_robustness_from_data(topo, balance_by="ppg")
        self.assertEqual(rob["total_groups_analyzed"], 0)
        self.assertEqual(rob["balance_criterion"], "ppg")
        db.close()
        engine.dispose()


class TestTopologyMulticriteriaFromData(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_db(self.db)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_multicriteria_equals_legacy_3x(self):
        topo = get_topology_data(self.db, k=2)
        wrapper = get_topology_robustness_multicriteria(self.db, k=2)
        helper = get_topology_robustness_multicriteria_from_data(topo)
        self.assertEqual(wrapper, helper)
        self.assertIn("ppg", helper)
        self.assertIn("regiao", helper)
        self.assertIn("nota", helper)
        self.assertEqual(len(helper["multicriteria_summary"]), 3)

    def test_multicriteria_empty_corpus(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine)
        db = Session()
        topo = get_topology_data(db, k=2)
        mc = get_topology_robustness_multicriteria_from_data(topo)
        self.assertEqual(mc["ppg"]["total_groups_analyzed"], 0)
        db.close()
        engine.dispose()


class TestTopologyDocumentsSliceConsistency(unittest.TestCase):
    def setUp(self):
        invalidate_all()
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        seed_db(self.db)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        invalidate_all()

    def test_pagination_slice_consistency(self):
        topo = get_topology_data(self.db, k=2)
        metadata = topo["metadata"]
        self.assertEqual(len(metadata), 4)
        sliced = metadata[1:3]
        self.assertEqual(len(sliced), 2)
        self.assertEqual(sliced[0]["id"], metadata[1]["id"])


if __name__ == "__main__":
    unittest.main()
