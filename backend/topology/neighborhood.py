import numpy as np
from sklearn.neighbors import NearestNeighbors
from typing import List, Tuple, Any


def build_knn_graph(
    X: np.ndarray, k: int = 15
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Constrói o grafo de vizinhos mais próximos (k-NN) usando distância de cosseno.
    Retorna (distances, indices) excluindo o próprio documento (auto-vizinho).
    distances: matriz (N, k) com distâncias de cosseno [0, 2].
    indices: matriz (N, k) com índices dos vizinhos.
    """
    N = X.shape[0]
    if N <= 1:
        return np.empty((N, 0)), np.empty((N, 0), dtype=int)

    # Precisamos pedir k+1 vizinhos porque o documento i é o seu próprio vizinho mais próximo (distância 0)
    actual_k = min(k + 1, N)

    nn = NearestNeighbors(n_neighbors=actual_k, metric="cosine", algorithm="brute")
    nn.fit(X)
    distances, indices = nn.kneighbors(X)

    # Remover a primeira coluna se for o próprio elemento (índice i na linha i)
    filtered_distances = []
    filtered_indices = []

    for i in range(N):
        row_indices = indices[i]
        row_distances = distances[i]

        # Filtra o próprio i caso esteja na lista
        mask = row_indices != i
        valid_idx = row_indices[mask][:k]
        valid_dist = row_distances[mask][:k]

        filtered_indices.append(valid_idx)
        filtered_distances.append(valid_dist)

    return np.array(filtered_distances), np.array(filtered_indices)


def compute_integration_and_homophily(
    knn_indices: np.ndarray, group_labels: List[Any]
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Calcula os índices de Integração e Homofilia para cada documento.
    Integração: Proporção de vizinhos k-NN pertencentes a grupos diferentes.
    Homofilia: Proporção de vizinhos k-NN pertencentes ao mesmo grupo (1 - Integração).
    """
    N = len(group_labels)
    if N == 0 or knn_indices.size == 0:
        return np.zeros(N), np.zeros(N)

    integration = np.zeros(N)
    homophily = np.zeros(N)

    for i in range(N):
        own_group = group_labels[i]
        neighbors_idx = knn_indices[i]
        k_count = len(neighbors_idx)

        if k_count == 0:
            integration[i] = 0.0
            homophily[i] = 1.0
            continue

        external_count = sum(
            1 for idx in neighbors_idx if group_labels[idx] != own_group
        )
        integration[i] = round(external_count / k_count, 4)
        homophily[i] = round(1.0 - integration[i], 4)

    return integration, homophily
