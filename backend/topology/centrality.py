import numpy as np
from scipy.stats import rankdata
from typing import Dict, Any


def compute_cosine_similarity_to_centroid(
    X: np.ndarray, centroid: np.ndarray
) -> np.ndarray:
    """
    Calcula a similaridade de cosseno de cada vetor em X (N, D) em relação ao centroide (D,).
    Retorna array 1D de tamanho N com valores em [-1.0, 1.0].
    """
    if X.size == 0 or centroid.size == 0:
        return np.array([])

    norm_centroid = np.linalg.norm(centroid)
    if norm_centroid == 0:
        return np.zeros(X.shape[0])

    norm_X = np.linalg.norm(X, axis=1)
    norm_X[norm_X == 0] = 1e-10  # Evita divisão por zero

    dot_products = np.dot(X, centroid)
    similarities = dot_products / (norm_X * norm_centroid)

    # Clipping para evitar pequenas imprecisões numéricas fora de [-1, 1]
    return np.clip(similarities, -1.0, 1.0)


def compute_centrality_percentiles(similarities: np.ndarray) -> np.ndarray:
    """
    Converte pontuações brutas de similaridade em percentis (0.0 a 100.0).
    """
    if similarities.size == 0:
        return np.array([])
    if len(similarities) == 1:
        return np.array([100.0])

    ranks = rankdata(similarities, method="average")
    percentiles = (ranks - 1.0) / (len(similarities) - 1.0) * 100.0
    return np.round(percentiles, 2)


def compute_group_centralities(
    group_centroids: Dict[Any, np.ndarray], global_centroid: np.ndarray
) -> Dict[Any, float]:
    """
    Calcula a centralidade de cada grupo (similaridade do centroide do grupo em relação ao centroide global).
    """
    if not group_centroids or global_centroid.size == 0:
        return {}

    result = {}
    for group_key, g_vec in group_centroids.items():
        sim = float(compute_cosine_similarity_to_centroid(g_vec.reshape(1, -1), global_centroid)[0])
        result[group_key] = round(sim, 6)

    return result
