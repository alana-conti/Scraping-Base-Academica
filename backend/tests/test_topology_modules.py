import unittest
import numpy as np
from backend.topology.centroids import (
    compute_global_centroid,
    compute_group_centroids,
    compute_balanced_centroid,
)
from backend.topology.centrality import (
    compute_cosine_similarity_to_centroid,
    compute_centrality_percentiles,
    compute_group_centralities,
)
from backend.topology.neighborhood import (
    build_knn_graph,
    compute_integration_and_homophily,
)
from backend.topology.density import (
    compute_local_density,
    compute_group_cohesion,
    compute_intragroup_knn_density,
    compute_intergroup_knn_density,
)
from backend.topology.typology import classify_quadrants, get_typology_counts
from backend.topology.balancing import (
    compute_spearman_rank_correlation,
    compare_observed_vs_balanced,
)


class TestTopologyCentroids(unittest.TestCase):
    def setUp(self):
        self.X = np.array([
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
            [1.0, 1.0, 0.0],
        ])
        self.groups = ["A", "A", "B", "B"]

    def test_global_centroid(self):
        centroid = compute_global_centroid(self.X, normalize=True)
        self.assertEqual(centroid.shape, (3,))
        # Norma unitária
        self.assertAlmostEqual(np.linalg.norm(centroid), 1.0, places=5)

    def test_group_centroids(self):
        group_c = compute_group_centroids(self.X, self.groups, normalize=True)
        self.assertIn("A", group_c)
        self.assertIn("B", group_c)
        self.assertAlmostEqual(np.linalg.norm(group_c["A"]), 1.0, places=5)

    def test_balanced_centroid(self):
        group_c = compute_group_centroids(self.X, self.groups, normalize=True)
        bal_c = compute_balanced_centroid(group_c, normalize=True)
        self.assertEqual(bal_c.shape, (3,))
        self.assertAlmostEqual(np.linalg.norm(bal_c), 1.0, places=5)


class TestTopologyCentrality(unittest.TestCase):
    def setUp(self):
        self.X = np.array([
            [1.0, 0.0],
            [0.0, 1.0],
            [1.0, 1.0],
        ])
        self.centroid = np.array([1.0, 0.0])

    def test_cosine_similarity(self):
        sims = compute_cosine_similarity_to_centroid(self.X, self.centroid)
        self.assertEqual(len(sims), 3)
        self.assertAlmostEqual(sims[0], 1.0, places=5)
        self.assertAlmostEqual(sims[1], 0.0, places=5)
        self.assertAlmostEqual(sims[2], np.sqrt(2) / 2, places=4)

    def test_percentiles(self):
        sims = np.array([0.2, 0.5, 0.9])
        percentiles = compute_centrality_percentiles(sims)
        self.assertEqual(len(percentiles), 3)
        self.assertEqual(percentiles[0], 0.0)
        self.assertEqual(percentiles[2], 100.0)

    def test_group_centralities(self):
        group_c = {"A": np.array([1.0, 0.0]), "B": np.array([0.0, 1.0])}
        g_sims = compute_group_centralities(group_c, self.centroid)
        self.assertEqual(g_sims["A"], 1.0)
        self.assertEqual(g_sims["B"], 0.0)


class TestTopologyNeighborhood(unittest.TestCase):
    def setUp(self):
        self.X = np.array([
            [1.0, 0.0],
            [0.9, 0.1],
            [0.0, 1.0],
            [0.1, 0.9],
        ])
        self.groups = ["Group1", "Group1", "Group2", "Group2"]

    def test_knn_graph(self):
        distances, indices = build_knn_graph(self.X, k=2)
        self.assertEqual(indices.shape[0], 4)
        self.assertEqual(indices.shape[1], 2)
        # O vizinho mais próximo de [1,0] deve ser [0.9, 0.1] (índice 1)
        self.assertEqual(indices[0][0], 1)

    def test_integration_homofilia(self):
        _, indices = build_knn_graph(self.X, k=2)
        integration, homofilia = compute_integration_and_homophily(indices, self.groups)
        self.assertEqual(len(integration), 4)
        self.assertEqual(len(homofilia), 4)
        # Para elemento 0 (Group1), vizinho 1 é Group1 (interno) e vizinho 3 é Group2 (externo)
        for i in range(4):
            self.assertAlmostEqual(integration[i] + homofilia[i], 1.0, places=4)


class TestTopologyDensity(unittest.TestCase):
    def setUp(self):
        self.distances = np.array([
            [0.05, 0.10],
            [0.05, 0.20],
        ])
        self.X = np.array([
            [1.0, 0.0],
            [0.99, 0.01],
            [0.0, 1.0],
        ])
        self.groups = ["A", "A", "B"]

    def test_local_density(self):
        densities = compute_local_density(self.distances)
        self.assertEqual(len(densities), 2)
        self.assertAlmostEqual(densities[0], 1.0 - 0.075, places=4)

    def test_group_cohesion(self):
        cohesions = compute_group_cohesion(self.X, self.groups)
        self.assertIn("A", cohesions)
        self.assertGreater(cohesions["A"], 0.9)
        self.assertNotIn("B", cohesions)

    def test_intragroup_knn_density(self):
        intra_dens = compute_intragroup_knn_density(self.X, self.groups, k=1)
        self.assertEqual(len(intra_dens), 3)
        self.assertGreater(intra_dens[0], 0.9)
        self.assertTrue(np.isnan(intra_dens[2]))  # Grupo B não tem vizinho intragrupo

    def test_intergroup_knn_density(self):
        distances, indices = build_knn_graph(self.X, k=2)
        inter_dens = compute_intergroup_knn_density(indices, distances, self.groups)
        self.assertEqual(len(inter_dens), 3)
        # Para elemento 0 (Grupo A), vizinho de Grupo B existe no k-NN
        self.assertFalse(np.isnan(inter_dens[0]))


class TestTopologyTypology(unittest.TestCase):
    def setUp(self):
        self.centralities = np.array([0.9, 0.8, 0.3, 0.2])
        self.densities = np.array([0.9, 0.2, 0.8, 0.2])

    def test_classify_quadrants(self):
        labels, thresholds = classify_quadrants(self.centralities, self.densities, method="median")
        self.assertEqual(len(labels), 4)
        self.assertEqual(labels[0], "nucleo_consolidado")     # Q1
        self.assertEqual(labels[1], "nucleo_heterogeneo")     # Q2
        self.assertEqual(labels[2], "especialidade_consolidada") # Q3
        self.assertEqual(labels[3], "periferia_dispersa")     # Q4

    def test_counts(self):
        labels, _ = classify_quadrants(self.centralities, self.densities)
        counts = get_typology_counts(labels)
        self.assertEqual(counts["nucleo_consolidado"], 1)
        self.assertEqual(counts["periferia_dispersa"], 1)


class TestTopologyBalancing(unittest.TestCase):
    def setUp(self):
        self.ranks_a = [1, 2, 3, 4]
        self.ranks_b = [1, 2, 4, 3]
        self.X = np.array([
            [1.0, 0.0],
            [0.9, 0.1],
            [0.0, 1.0],
            [0.1, 0.9],
        ])
        self.groups = ["G1", "G1", "G2", "G2"]

    def test_spearman_correlation(self):
        corr = compute_spearman_rank_correlation(self.ranks_a, self.ranks_b)
        self.assertGreater(corr, 0.5)

    def test_compare_observed_vs_balanced(self):
        summary, comps = compare_observed_vs_balanced(self.X, self.groups)
        self.assertIn("spearman_rank_correlation", summary)
        self.assertEqual(len(comps), 2)


if __name__ == "__main__":
    unittest.main()
