import numpy as np
from typing import Dict, List, Any


def normalize_vector(v: np.ndarray) -> np.ndarray:
    """Normaliza um vetor para norma L2 unitária."""
    norm = np.linalg.norm(v)
    if norm > 0:
        return v / norm
    return v


def compute_global_centroid(X: np.ndarray, normalize: bool = True) -> np.ndarray:
    """
    Calcula o centroide global do campo (vetor médio de todas as publicações).
    X tem formato (N, D).
    """
    if X.size == 0 or X.shape[0] == 0:
        return np.array([])

    mean_vec = np.mean(X, axis=0)
    if normalize:
        return normalize_vector(mean_vec)
    return mean_vec


def compute_group_centroids(
    X: np.ndarray, group_labels: List[Any], normalize: bool = True
) -> Dict[Any, np.ndarray]:
    """
    Calcula o centroide de cada grupo (PPG, Região ou Nota CAPES).
    Retorna dicionário {label_do_grupo: vetor_centroide}.
    """
    if X.size == 0 or len(group_labels) != X.shape[0]:
        return {}

    unique_labels = list(set(group_labels))
    centroids = {}

    for label in unique_labels:
        indices = [i for i, l in enumerate(group_labels) if l == label]
        if indices:
            sub_X = X[indices]
            mean_vec = np.mean(sub_X, axis=0)
            centroids[label] = normalize_vector(mean_vec) if normalize else mean_vec

    return centroids


def compute_balanced_centroid(
    group_centroids: Dict[Any, np.ndarray], normalize: bool = True
) -> np.ndarray:
    """
    Calcula o centroide balanceado do campo como a média não ponderada
    dos centroides dos grupos (eliminando viés de volume por grupo).
    """
    if not group_centroids:
        return np.array([])

    vectors = list(group_centroids.values())
    stacked = np.array(vectors)
    mean_vec = np.mean(stacked, axis=0)
    if normalize:
        return normalize_vector(mean_vec)
    return mean_vec


def compute_subsampled_bootstrap_centroid(
    X: np.ndarray,
    group_labels: List[Any],
    sample_size: int = 10,
    n_iterations: int = 20,
    normalize: bool = True,
    seed: int = 42,
) -> np.ndarray:
    """
    Sorteia X publicações de cada grupo, repetindo o experimento n_iterations vezes,
    retornando a média final dos centroides obtidos nas iterações.
    """
    if X.size == 0 or len(group_labels) != X.shape[0]:
        return np.array([])

    rng = np.random.RandomState(seed)
    label_to_indices = {}
    for i, lbl in enumerate(group_labels):
        label_to_indices.setdefault(lbl, []).append(i)

    iter_centroids = []
    for _ in range(n_iterations):
        sampled_indices = []
        for lbl, idxs in label_to_indices.items():
            if not idxs:
                continue
            k_sample = min(len(idxs), sample_size)
            chosen = rng.choice(idxs, size=k_sample, replace=False)
            sampled_indices.extend(chosen)

        if sampled_indices:
            sub_vec = np.mean(X[sampled_indices], axis=0)
            iter_centroids.append(sub_vec)

    if not iter_centroids:
        return np.array([])

    final_vec = np.mean(iter_centroids, axis=0)
    if normalize:
        return normalize_vector(final_vec)
    return final_vec


def compute_three_centroid_variations(
    X: np.ndarray,
    group_labels: List[Any],
    sample_size: int = 10,
    n_iterations: int = 20,
) -> Dict[str, np.ndarray]:
    """
    Retorna as 3 variações do cálculo de centroide:
    1. observed: Estrutura total observada (bruta)
    2. balanced_group_means: Média das médias de cada subgrupo específico
    3. subsampled_bootstrap: Amostragem sorteada (Monte Carlo) com X publicações por grupo
    """
    obs = compute_global_centroid(X)
    grp_centroids = compute_group_centroids(X, group_labels)
    bal = compute_balanced_centroid(grp_centroids)
    sub = compute_subsampled_bootstrap_centroid(
        X, group_labels, sample_size=sample_size, n_iterations=n_iterations
    )

    return {
        "observed": obs,
        "balanced_group_means": bal,
        "subsampled_bootstrap": sub,
    }
