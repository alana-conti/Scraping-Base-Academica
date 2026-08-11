import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from typing import Dict, List, Any


def compute_local_density(knn_distances: np.ndarray) -> np.ndarray:
    """
    Calcula a densidade semântica local de cada documento como a média das
    similaridades de cosseno dos seus k vizinhos mais próximos.
    knn_distances contêm distâncias de cosseno (1 - similarity).
    """
    if knn_distances.size == 0:
        return np.array([])

    # Similaridade de cosseno = 1 - distância de cosseno
    knn_similarities = 1.0 - knn_distances
    densities = np.mean(knn_similarities, axis=1)

    return np.round(np.clip(densities, -1.0, 1.0), 6)


def compute_group_cohesion(
    X: np.ndarray, group_labels: List[Any]
) -> Dict[Any, float]:
    """
    Calcula a coesão interna de cada grupo (média das similaridades cruzadas par-a-par
    dos documentos pertencentes ao grupo).
    """
    if X.size == 0 or len(group_labels) != X.shape[0]:
        return {}

    unique_labels = list(set(group_labels))
    cohesion_dict = {}

    for label in unique_labels:
        indices = [i for i, l in enumerate(group_labels) if l == label]
        size = len(indices)

        if size > 1:
            sub_X = X[indices]
            sim_matrix = cosine_similarity(sub_X)
            # Soma do triângulo superior (excluindo a diagonal principal)
            sum_upper = np.triu(sim_matrix, 1).sum()
            num_pairs = size * (size - 1) / 2
            mean_cohesion = float(sum_upper / num_pairs)
        else:
            # Não há pares para estimar a coesão de um grupo unitário.
            continue

        cohesion_dict[label] = round(mean_cohesion, 6)

    return cohesion_dict


def compute_intragroup_knn_density(
    X: np.ndarray, group_labels: List[Any], k: int = 10
) -> np.ndarray:
    """
    Calcula a densidade intragrupo de cada documento, considerando apenas os seus
    k vizinhos mais próximos pertencentes ao MESMO subgrupo (PPG, Região ou Nota CAPES).
    """
    N = X.shape[0]
    if N == 0 or len(group_labels) != N:
        return np.zeros(N)

    from .neighborhood import build_knn_graph

    intragroup_densities = np.full(N, np.nan)
    unique_labels = set(group_labels)

    for label in unique_labels:
        indices = [i for i, l in enumerate(group_labels) if l == label]
        size = len(indices)

        if size > 1:
            sub_X = X[indices]
            sub_k = min(k, size - 1)
            sub_distances, _ = build_knn_graph(sub_X, k=sub_k)
            if sub_distances.size > 0:
                sub_densities = compute_local_density(sub_distances)
                for idx_in_sub, global_idx in enumerate(indices):
                    intragroup_densities[global_idx] = sub_densities[idx_in_sub]
            else:
                for global_idx in indices:
                    intragroup_densities[global_idx] = 1.0
        # Para grupos unitários a densidade intragrupo é indefinida: não existe
        # vizinho do mesmo grupo. Usar 1.0 criava uma falsa impressão de coesão.

    return np.round(np.clip(intragroup_densities, -1.0, 1.0), 6)


def compute_intergroup_knn_density(
    knn_indices: np.ndarray, knn_distances: np.ndarray, group_labels: List[Any]
) -> np.ndarray:
    """
    Calcula a densidade intergrupo (externa) de cada documento, considerando a similaridade
    média dos vizinhos k-NN que pertencem a OUTROS subgrupos.
    """
    N = len(group_labels)
    if N == 0 or knn_indices.size == 0 or knn_distances.size == 0:
        return np.full(N, np.nan)

    intergroup_densities = np.full(N, np.nan)

    for i in range(N):
        own_group = group_labels[i]
        neighbors_idx = knn_indices[i]
        neighbors_dist = knn_distances[i]

        external_sims = [
            1.0 - dist
            for idx, dist in zip(neighbors_idx, neighbors_dist)
            if group_labels[idx] != own_group
        ]

        if external_sims:
            intergroup_densities[i] = np.mean(external_sims)

    return np.round(np.clip(intergroup_densities, -1.0, 1.0), 6)

