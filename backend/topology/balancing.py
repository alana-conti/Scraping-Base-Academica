import numpy as np
from scipy.stats import spearmanr
from typing import Dict, List, Any, Tuple
from .centroids import compute_group_centroids, compute_balanced_centroid, compute_global_centroid
from .centrality import compute_cosine_similarity_to_centroid


def compute_spearman_rank_correlation(
    ranks_a: List[float], ranks_b: List[float]
) -> float:
    """
    Calcula o coeficiente de correlação de postos de Spearman entre duas ordenações.
    Retorna valor em [-1.0, 1.0].
    """
    if len(ranks_a) < 2 or len(ranks_b) < 2 or len(ranks_a) != len(ranks_b):
        return 1.0

    corr, _ = spearmanr(ranks_a, ranks_b)
    if np.isnan(corr):
        return 1.0
    return float(round(corr, 6))


def compare_observed_vs_balanced(
    X: np.ndarray, group_labels: List[Any]
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Compara as 3 técnicas de cálculo do centroide e ranqueamento:
    1. Estrutura Observada (ponderada pelo volume bruto)
    2. Estrutura Balanceada (média das médias dos grupos)
    3. Estrutura Subamostrada (Monte Carlo de X publicações por grupo)

    Retorna:
    (summary_dict, list_of_group_comparisons)
    """
    if X.size == 0 or len(group_labels) != X.shape[0]:
        return {}, []

    # 1. Centroide Observado, Balanceado e Subamostrado
    from .centroids import compute_subsampled_bootstrap_centroid

    obs_global_centroid = compute_global_centroid(X)
    group_centroids = compute_group_centroids(X, group_labels)
    bal_global_centroid = compute_balanced_centroid(group_centroids)
    sub_global_centroid = compute_subsampled_bootstrap_centroid(X, group_labels, sample_size=10, n_iterations=20)

    if obs_global_centroid.size == 0 or bal_global_centroid.size == 0:
        return {}, []

    # Shift (deslocamento) entre o centroide bruto e o balanceado
    centroid_drift = float(
        1.0 - compute_cosine_similarity_to_centroid(
            obs_global_centroid.reshape(1, -1), bal_global_centroid
        )[0]
    )

    # Shift (deslocamento) entre o centroide bruto e o amostrado
    sub_centroid_drift = float(
        1.0 - compute_cosine_similarity_to_centroid(
            obs_global_centroid.reshape(1, -1), sub_global_centroid
        )[0]
    ) if sub_global_centroid.size > 0 else 0.0

    # 2. Centralidade dos grupos nas 3 técnicas
    group_keys = list(group_centroids.keys())
    obs_centralities = []
    bal_centralities = []
    sub_centralities = []

    for g_key in group_keys:
        g_vec = group_centroids[g_key].reshape(1, -1)
        sim_obs = float(compute_cosine_similarity_to_centroid(g_vec, obs_global_centroid)[0])
        sim_bal = float(compute_cosine_similarity_to_centroid(g_vec, bal_global_centroid)[0])
        sim_sub = float(compute_cosine_similarity_to_centroid(g_vec, sub_global_centroid)[0]) if sub_global_centroid.size > 0 else sim_bal

        obs_centralities.append(sim_obs)
        bal_centralities.append(sim_bal)
        sub_centralities.append(sim_sub)

    # Ordenações (ranks)
    obs_ranks = np.argsort(np.argsort(-np.array(obs_centralities))) + 1
    bal_ranks = np.argsort(np.argsort(-np.array(bal_centralities))) + 1
    sub_ranks = np.argsort(np.argsort(-np.array(sub_centralities))) + 1

    spearman_corr_bal = compute_spearman_rank_correlation(
        obs_ranks.tolist(), bal_ranks.tolist()
    )
    spearman_corr_sub = compute_spearman_rank_correlation(
        obs_ranks.tolist(), sub_ranks.tolist()
    )

    group_comparisons = []
    for i, g_key in enumerate(group_keys):
        shift_bal = int(obs_ranks[i] - bal_ranks[i])
        shift_sub = int(obs_ranks[i] - sub_ranks[i])
        obs_c = float(obs_centralities[i])
        bal_c = float(bal_centralities[i])
        sub_c = float(sub_centralities[i])
        delta_bal = float(bal_c - obs_c)
        delta_sub = float(sub_c - obs_c)
        doc_count = sum(1 for lbl in group_labels if str(lbl) == str(g_key))

        group_comparisons.append(
            {
                "group_key": str(g_key),
                "total_docs": doc_count,
                "centralidade_observada": round(obs_c, 6),
                "centralidade_balanceada": round(bal_c, 6),
                "centralidade_amostrada": round(sub_c, 6),
                "delta_centralidade": round(delta_bal, 6),
                "delta_amostrada": round(delta_sub, 6),
                "observed_rank": int(obs_ranks[i]),
                "balanced_rank": int(bal_ranks[i]),
                "subsampled_rank": int(sub_ranks[i]),
                "rank_change": shift_bal,
                "subsampled_rank_change": shift_sub,
                "observed_centrality": round(obs_c, 6),
                "balanced_centrality": round(bal_c, 6),
                "subsampled_centrality": round(sub_c, 6),
                "rank_shift": shift_bal,
            }
        )

    # Ordenar lista por ranking observado
    group_comparisons.sort(key=lambda x: x["observed_rank"])

    stability_label = "ALTA"
    if spearman_corr_bal < 0.70:
        stability_label = "BAIXA"
    elif spearman_corr_bal < 0.88:
        stability_label = "MODERADA"

    summary = {
        "spearman_rank_correlation": round(spearman_corr_bal, 6),
        "spearman_subsampled_correlation": round(spearman_corr_sub, 6),
        "stability_index": stability_label,
        "centroid_drift": round(centroid_drift, 6),
        "subsampled_centroid_drift": round(sub_centroid_drift, 6),
        "total_groups_analyzed": len(group_keys),
    }

    return summary, group_comparisons
