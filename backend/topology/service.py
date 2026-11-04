import json
import math
import numpy as np
from sqlalchemy.orm import Session, joinedload
from typing import Dict, List, Any, Optional

from ..database import models
from ..utils.cache import topology_cached
from .centroids import (
    compute_global_centroid,
    compute_group_centroids,
    compute_balanced_centroid,
    compute_three_centroid_variations,
)
from .centrality import (
    compute_cosine_similarity_to_centroid,
    compute_centrality_percentiles,
)
from .neighborhood import build_knn_graph, compute_integration_and_homophily
from .density import (
    compute_local_density,
    compute_intragroup_knn_density,
    compute_intergroup_knn_density,
    compute_group_cohesion,
)
from .typology import classify_quadrants, get_typology_counts
from .balancing import compare_observed_vs_balanced


def _empty_topology() -> Dict[str, Any]:
    return {
        "metadata": [],
        "vectors": np.array([]),
        "global_centroid": np.array([]),
        "centralities": np.array([]),
        "percentiles": np.array([]),
        "densities": np.array([]),
        "integrations": np.array([]),
        "homophilies": np.array([]),
        "typologies": [],
        "thresholds": {},
    }


def _similarity_to_own_group_centroid(
    X: np.ndarray, labels: List[Any], centroids: Dict[Any, np.ndarray], fallback: np.ndarray
) -> np.ndarray:
    """Cosseno de cada doc ao centroide do próprio grupo (vetorizado por grupo)."""
    out = np.array(fallback, dtype=float, copy=True)
    by_label: Dict[Any, List[int]] = {}
    for i, lab in enumerate(labels):
        by_label.setdefault(lab, []).append(i)
    for lab, idx in by_label.items():
        if lab in centroids:
            out[idx] = compute_cosine_similarity_to_centroid(X[idx], centroids[lab])
    return out


def _build_corpus(
    db: Session,
    engine: str,
    dataset: str,
    university: Optional[str],
    ppg: Optional[str],
) -> Optional[Dict[str, Any]]:
    """Estágio A — independe de k e de threshold_method.

    Carrega vetores (float32) + metadados e calcula o que só depende do corpus:
    centroide/centralidade global, IPL por grupo, coesão por grupo e PCA 3D.
    """
    model_cls = (
        models.PublicationEmbeddingReduzido
        if dataset in ("reduzido", "pares")
        else models.PublicationEmbedding
    )
    query = (
        db.query(model_cls)
        .options(
            joinedload(model_cls.publication)
            .joinedload(models.Publication.ppg)
            .joinedload(models.PPG.university)
        )
        .join(models.Publication)
    )

    if university:
        query = query.join(models.PPG).join(models.University).filter(
            models.University.name == university
        )
    if ppg:
        if not university:
            query = query.join(models.PPG)
        query = query.filter(models.PPG.nome_programa == ppg)

    results = query.all()

    # Vetores via Chroma (dual-read em batch) — evita json.loads por linha no SQLite.
    from ..vectorstore import store as _vs

    try:
        vec_map = _vs.resolve_vectors(
            db,
            dataset=dataset,
            engine=engine,
            publication_ids=[r.publication_id for r in results],
            as_array=True,
        )
    except Exception as e:
        print(f"[chroma] resolve falhou, usando legado: {e}")
        vec_map = None

    vectors = []
    metadata = []

    for r in results:
        if vec_map is not None:
            v = vec_map.get(r.publication_id)
            if v is None or r.publication is None:
                continue
        else:
            if engine == "tfidf":
                target_field = (
                    getattr(r, "vetorizacao_tf_idf_2gram", None)
                    if dataset == "pares"
                    else getattr(r, "vetorizacao_tf_idf", None)
                )
            else:
                target_field = getattr(r, "embeddings_ia", None)

            if not target_field or not r.publication:
                continue
            try:
                v = json.loads(target_field)
            except:
                continue
        try:
            pub = r.publication
            ppg_obj = pub.ppg
            uni_obj = ppg_obj.university if ppg_obj else None

            uni_name = (
                uni_obj.acronym or uni_obj.name if uni_obj else "N/A"
            )
            ppg_sigla = ppg_obj.sigla if ppg_obj and ppg_obj.sigla else "N/A"
            ppg_nome = ppg_obj.nome_programa if ppg_obj else "N/A"
            regiao = uni_obj.region if uni_obj and uni_obj.region else "N/A"
            nota = (
                str(ppg_obj.nota_capes)
                if ppg_obj and ppg_obj.nota_capes
                else "N/A"
            )

            vectors.append(v)
            metadata.append(
                {
                    "id": pub.id,
                    "titulo": pub.titulo,
                    "autor": pub.autor or "N/A",
                    "ano": pub.ano,
                    "universidade": uni_obj.name if uni_obj else "N/A",
                    "sigla_uni": uni_name,
                    "ppg": ppg_nome,
                    "sigla_ppg": ppg_sigla,
                    "regiao": regiao,
                    "nota_capes": nota,
                    "ppg_key": f"{ppg_sigla}/{uni_name}",
                }
            )
        except:
            continue

    if not vectors:
        return None

    X = np.asarray(np.stack([np.asarray(v, dtype=np.float32) for v in vectors]))
    del vectors, vec_map

    # 1. Centroide e Centralidade Global
    global_centroid = compute_global_centroid(X)
    centralities = compute_cosine_similarity_to_centroid(X, global_centroid)
    percentiles = compute_centrality_percentiles(centralities)

    labels_ppg = [m["ppg_key"] for m in metadata]
    labels_regiao = [m["regiao"] for m in metadata]
    labels_capes = [m["nota_capes"] for m in metadata]

    # Centroides por grupo → Índices de Posição Local (IPLPPG, IPLRG, IPLNC)
    ipl_ppg = _similarity_to_own_group_centroid(
        X, labels_ppg, compute_group_centroids(X, labels_ppg), centralities
    )
    ipl_rg = _similarity_to_own_group_centroid(
        X, labels_regiao, compute_group_centroids(X, labels_regiao), centralities
    )
    ipl_nc = _similarity_to_own_group_centroid(
        X, labels_capes, compute_group_centroids(X, labels_capes), centralities
    )

    # Projeção PCA 3D para mapas de espaço vetorial
    if X.shape[0] >= 3:
        try:
            from sklearn.decomposition import PCA
            coords_3d = PCA(n_components=3).fit_transform(X)
        except Exception:
            coords_3d = np.zeros((X.shape[0], 3))
    else:
        coords_3d = np.zeros((X.shape[0], 3))

    return {
        "X": X,
        "metadata": metadata,
        "labels_ppg": labels_ppg,
        "labels_regiao": labels_regiao,
        "labels_capes": labels_capes,
        "global_centroid": global_centroid,
        "centralities": centralities,
        "percentiles": percentiles,
        "ipl_ppg": ipl_ppg,
        "ipl_rg": ipl_rg,
        "ipl_nc": ipl_nc,
        "cohesion_ppg": compute_group_cohesion(X, labels_ppg),
        "cohesion_regiao": compute_group_cohesion(X, labels_regiao),
        "cohesion_capes": compute_group_cohesion(X, labels_capes),
        "coords_3d": coords_3d,
    }


def _compute_knn_stage(corpus: Dict[str, Any], k: int) -> Dict[str, Any]:
    """Estágio B — depende de k (k-NN, densidades, integração/homofilia)."""
    X = corpus["X"]
    knn_distances, knn_indices = build_knn_graph(X, k=k)
    densities = compute_local_density(knn_distances)

    out: Dict[str, Any] = {"densities": densities}
    for suffix, labels in (
        ("ppg", corpus["labels_ppg"]),
        ("rg", corpus["labels_regiao"]),
        ("nc", corpus["labels_capes"]),
    ):
        integ, homo = compute_integration_and_homophily(knn_indices, labels)
        out[f"integracao_{suffix}"] = integ
        out[f"homofilia_{suffix}"] = homo
        out[f"intragroup_{suffix}"] = compute_intragroup_knn_density(X, labels, k=k)
        out[f"intergroup_{suffix}"] = compute_intergroup_knn_density(
            knn_indices, knn_distances, labels
        )
    return out


def _assemble_topology(
    corpus: Dict[str, Any], knn: Dict[str, Any], threshold_method: str
) -> Dict[str, Any]:
    """Estágio C — depende de threshold_method (tipologia) e monta os metadados."""
    X = corpus["X"]
    centralities = corpus["centralities"]
    percentiles = corpus["percentiles"]
    densities = knn["densities"]
    coords_3d = corpus["coords_3d"]

    typologies, thresholds = classify_quadrants(centralities, densities, method=threshold_method)

    metadata = []
    for i, base in enumerate(corpus["metadata"]):
        item = dict(base)  # cópia: o estágio A é compartilhado entre thresholds/k
        perc = float(percentiles[i])
        if perc >= 80.0:
            pos_zona = "nucleo"
            pos_label = "Núcleo Global (Top 20%)"
        elif perc >= 20.0:
            pos_zona = "intermediario"
            pos_label = "Zona Intermediária (60% Centrais)"
        else:
            pos_zona = "periferia"
            pos_label = "Periferia Global (Bottom 20%)"

        p_key = item["ppg_key"]
        r_key = item["regiao"]
        c_key = item["nota_capes"]

        item["centralidade_global"] = float(round(centralities[i], 6))
        item["ipg"] = float(round(centralities[i], 6))
        item["ipl_ppg"] = float(round(corpus["ipl_ppg"][i], 6))
        item["ipl_rg"] = float(round(corpus["ipl_rg"][i], 6))
        item["ipl_nc"] = float(round(corpus["ipl_nc"][i], 6))
        item["posicao_global_zona"] = pos_zona
        item["posicao_global_label"] = pos_label
        item["centralidade_percentil"] = float(round(perc, 2))
        item["densidade_local"] = float(densities[i])
        item["densidade_global"] = float(densities[i])
        item["densidade_intragrupo_ppg"] = _finite_or_none(knn["intragroup_ppg"][i])
        item["densidade_intragrupo_rg"] = _finite_or_none(knn["intragroup_rg"][i])
        item["densidade_intragrupo_nc"] = _finite_or_none(knn["intragroup_nc"][i])
        item["densidade_intergrupo_ppg"] = _finite_or_none(knn["intergroup_ppg"][i])
        item["densidade_intergrupo_rg"] = _finite_or_none(knn["intergroup_rg"][i])
        item["densidade_intergrupo_nc"] = _finite_or_none(knn["intergroup_nc"][i])
        item["integracao_ppg"] = float(knn["integracao_ppg"][i])
        item["homofilia_ppg"] = float(knn["homofilia_ppg"][i])
        item["integracao_rg"] = float(knn["integracao_rg"][i])
        item["homofilia_rg"] = float(knn["homofilia_rg"][i])
        item["integracao_nc"] = float(knn["integracao_nc"][i])
        item["homofilia_nc"] = float(knn["homofilia_nc"][i])
        item["integracao"] = item["integracao_ppg"]
        item["homofilia"] = item["homofilia_ppg"]
        item["coesao_ppg"] = _finite_or_none(corpus["cohesion_ppg"].get(p_key))
        item["coesao_rg"] = _finite_or_none(corpus["cohesion_regiao"].get(r_key))
        item["coesao_nc"] = _finite_or_none(corpus["cohesion_capes"].get(c_key))
        item["tipologia_quadrante"] = typologies[i]
        item["coords_3d"] = [
            float(round(coords_3d[i, 0], 4)),
            float(round(coords_3d[i, 1], 4)),
            float(round(coords_3d[i, 2], 4)),
        ]
        metadata.append(item)

    return {
        "metadata": metadata,
        "vectors": X,
        "global_centroid": corpus["global_centroid"],
        "centralities": centralities,
        "percentiles": percentiles,
        "densities": densities,
        "integrations": knn["integracao_ppg"],
        "homophilies": knn["homofilia_ppg"],
        "typologies": typologies,
        "thresholds": thresholds,
    }


# Estágios cacheados separadamente (chaves distintas em topology_cache):
#   corpus: (engine, dataset, university, ppg)        — vetores + métricas k-independentes
#   knn:    (… + k)                                   — k-NN/densidades
#   dados:  (… + k + threshold_method) = get_topology_data
# Assim trocar k não relê o Chroma/PCA e trocar mean/median não refaz o k-NN.
@topology_cached
def _get_corpus(
    db: Session,
    engine: str = "ai",
    dataset: str = "completo",
    university: Optional[str] = None,
    ppg: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    return _build_corpus(db, engine, dataset, university, ppg)


@topology_cached
def _get_knn_stage(
    db: Session,
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    university: Optional[str] = None,
    ppg: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    corpus = _get_corpus(db, engine=engine, dataset=dataset, university=university, ppg=ppg)
    if corpus is None:
        return None
    return _compute_knn_stage(corpus, k)


def compute_topology_data_uncached(
    db: Session,
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    threshold_method: str = "mean",
    university: Optional[str] = None,
    ppg: Optional[str] = None,
) -> Dict[str, Any]:
    """Pipeline completo sempre fresco (ignora todos os caches de processo)."""
    corpus = _build_corpus(db, engine, dataset, university, ppg)
    if corpus is None:
        return _empty_topology()
    return _assemble_topology(corpus, _compute_knn_stage(corpus, k), threshold_method)


@topology_cached
def get_topology_data(
    db: Session,
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    threshold_method: str = "mean",
    university: Optional[str] = None,
    ppg: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Carrega embeddings e metadados, e calcula métricas topológicas para todas as publicações filtradas.
    """
    corpus = _get_corpus(db, engine=engine, dataset=dataset, university=university, ppg=ppg)
    if corpus is None:
        return _empty_topology()
    knn = _get_knn_stage(
        db, engine=engine, dataset=dataset, k=k, university=university, ppg=ppg
    )
    return _assemble_topology(corpus, knn, threshold_method)


def _finite_or_none(value):
    return float(value) if value is not None and np.isfinite(value) else None


def compute_similarity_histogram(
    centralities: np.ndarray,
    bin_size: float = 0.02,
) -> List[Dict[str, Any]]:
    """Calcula a distribuição em frequência da similaridade (IPG) em intervalos de tamanho bin_size."""
    if centralities is None or centralities.size == 0:
        return []

    min_sim = float(np.min(centralities))
    max_sim = 1.00

    start_bin = math.floor(min_sim / bin_size) * bin_size
    bins = []
    curr = start_bin
    while curr < max_sim:
        b_min = round(curr, 4)
        b_max = round(min(curr + bin_size, max_sim), 4)
        bins.append((b_min, b_max))
        curr += bin_size

    p20_val = float(np.percentile(centralities, 20))
    p80_val = float(np.percentile(centralities, 80))

    total = len(centralities)
    histogram = []

    for b_min, b_max in bins:
        if b_max == max_sim:
            mask = (centralities >= b_min) & (centralities <= b_max)
        else:
            mask = (centralities >= b_min) & (centralities < b_max)

        count = int(np.sum(mask))
        perc = round(float((count / total) * 100), 2) if total > 0 else 0.0

        mid_point = round((b_min + b_max) / 2, 4)
        if mid_point >= p80_val:
            zona = "nucleo"
            zona_label = "Núcleo Global (Top 20%)"
        elif mid_point < p20_val:
            zona = "periferia"
            zona_label = "Periferia Global (Bottom 20%)"
        else:
            zona = "intermediario"
            zona_label = "Zona Intermediária (60%)"

        histogram.append({
            "bin_label": f"{b_min:.2f} - {b_max:.2f}",
            "min_sim": b_min,
            "max_sim": b_max,
            "count": count,
            "percentage": perc,
            "zona": zona,
            "zona_label": zona_label,
        })

    return histogram


def _distribution_stats(values: np.ndarray) -> Dict[str, float]:
    values = np.asarray(values, dtype=float)
    if values.size == 0:
        return {"mean": 0.0, "median": 0.0, "std": 0.0, "iqr": 0.0}

    q25, q75 = np.percentile(values, [25, 75])
    return {
        "mean": round(float(np.mean(values)), 6),
        "median": round(float(np.median(values)), 6),
        "std": round(float(np.std(values, ddof=1)) if values.size > 1 else 0.0, 6),
        "iqr": round(float(q75 - q25), 6),
    }


def _add_group_quadrants(groups: List[Dict[str, Any]], method: str) -> None:
    """Classifica grupos pelas métricas do próprio grupo em cada visualização."""
    centroid_fields = {
        "obs": "centralidade_observada",
        "bal": "centralidade_balanceada",
        "sub": "centralidade_amostrada",
    }
    density_fields = {
        "global": "densidade_media",
        "intragroup": "densidade_intragrupo_media",
    }

    for centroid_mode, centroid_field in centroid_fields.items():
        for density_mode, density_field in density_fields.items():
            key = f"quadrante_grupo_{centroid_mode}_{density_mode}"
            valid_indices = [
                index
                for index, group in enumerate(groups)
                if group.get(centroid_field) is not None
                and group.get(density_field) is not None
            ]

            for group in groups:
                group[key] = "indeterminado"

            if not valid_indices:
                continue

            centralities = np.array([groups[index][centroid_field] for index in valid_indices])
            densities = np.array([groups[index][density_field] for index in valid_indices])
            labels, _ = classify_quadrants(centralities, densities, method=method)

            for index, label in zip(valid_indices, labels):
                groups[index][key] = label

    for group in groups:
        group["quadrante_grupo"] = group["quadrante_grupo_obs_global"]


# --- Pure helpers sem DB/I/O — usados por GET /analytics/topology/full para 1× pipeline ---
def get_topology_summary_from_data(
    topo_data: Dict[str, Any],
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    threshold_method: str = "mean",
) -> Dict[str, Any]:
    """Deriva summary a partir de topo_data já computado (sem recomputar k-NN/PCA)."""
    metadata = topo_data.get("metadata") or []

    if not metadata:
        return {
            "total_documents": 0,
            "engine": engine,
            "dataset": dataset,
            "k_neighbors": k,
            "field_density_mean": 0.0,
            "field_density_median": 0.0,
            "field_density_std": 0.0,
            "field_density_iqr": 0.0,
            "field_centrality_mean": 0.0,
            "field_centrality_median": 0.0,
            "field_centrality_std": 0.0,
            "field_centrality_iqr": 0.0,
            "field_homophily_mean": 0.0,
            "field_integration_mean": 0.0,
            "typology_counts": {},
            "posicao_global_distribution": {},
            "similarity_histogram": [],
        }

    typology_counts = get_typology_counts(topo_data.get("typologies", []))
    pos_counts = {
        "nucleo": sum(1 for m in metadata if m.get("posicao_global_zona") == "nucleo"),
        "intermediario": sum(1 for m in metadata if m.get("posicao_global_zona") == "intermediario"),
        "periferia": sum(1 for m in metadata if m.get("posicao_global_zona") == "periferia"),
    }

    density_stats = _distribution_stats(topo_data.get("densities", np.array([])))
    centrality_stats = _distribution_stats(topo_data.get("centralities", np.array([])))
    similarity_histogram = compute_similarity_histogram(topo_data.get("centralities", np.array([])), bin_size=0.05)

    return {
        "total_documents": len(metadata),
        "engine": engine,
        "dataset": dataset,
        "k_neighbors": k,
        "threshold_method": threshold_method,
        "field_density_mean": density_stats["mean"],
        "field_density_median": density_stats["median"],
        "field_density_std": density_stats["std"],
        "field_density_iqr": density_stats["iqr"],
        "field_centrality_mean": centrality_stats["mean"],
        "field_centrality_median": centrality_stats["median"],
        "field_centrality_std": centrality_stats["std"],
        "field_centrality_iqr": centrality_stats["iqr"],
        "field_homophily_mean": round(float(np.mean(topo_data.get("homophilies", np.array([0])))), 6),
        "field_integration_mean": round(float(np.mean(topo_data.get("integrations", np.array([0])))), 6),
        "typology_counts": typology_counts,
        "typology_distribution": typology_counts,
        "posicao_global_distribution": pos_counts,
        "similarity_histogram": similarity_histogram,
        "thresholds": topo_data.get("thresholds", {}),
    }


def get_topology_groups_from_data(
    topo_data: Dict[str, Any],
    group_by: str = "ppg",
    threshold_method: str = "mean",
) -> List[Dict[str, Any]]:
    """Deriva groups a partir de topo_data já computado."""
    metadata = topo_data.get("metadata") or []
    X = topo_data.get("vectors", np.array([]))

    if not metadata or (hasattr(X, "size") and X.size == 0):
        return []

    labels = []
    for item in metadata:
        if group_by == "regiao":
            labels.append(item["regiao"])
        elif group_by in ("nota", "nota_capes"):
            labels.append(f"Nota {item['nota_capes']}" if item["nota_capes"] != "N/A" else "Sem Nota")
        else:
            labels.append(item["ppg_key"])

    centroid_variations = compute_three_centroid_variations(X, labels, sample_size=10, n_iterations=20)
    obs_ref = centroid_variations["observed"]
    bal_ref = centroid_variations["balanced_group_means"]
    sub_ref = centroid_variations["subsampled_bootstrap"]

    groups_map: Dict[str, Dict[str, Any]] = {}
    for idx, item in enumerate(metadata):
        key = labels[idx]
        if key not in groups_map:
            groups_map[key] = {"group_key": key, "items": [], "indices": []}
        groups_map[key]["items"].append(item)
        groups_map[key]["indices"].append(idx)

    result: List[Dict[str, Any]] = []
    for key, g in groups_map.items():
        items = g["items"]
        indices = g["indices"]
        total_docs = len(items)
        group_X = X[indices]
        grp_centroid = np.mean(group_X, axis=0)
        norm_val = np.linalg.norm(grp_centroid)
        if norm_val > 0:
            grp_centroid = grp_centroid / norm_val

        sim_obs = float(compute_cosine_similarity_to_centroid(grp_centroid.reshape(1, -1), obs_ref)[0]) if obs_ref.size > 0 else 0.0
        sim_bal = float(compute_cosine_similarity_to_centroid(grp_centroid.reshape(1, -1), bal_ref)[0]) if bal_ref.size > 0 else 0.0
        sim_sub = float(compute_cosine_similarity_to_centroid(grp_centroid.reshape(1, -1), sub_ref)[0]) if sub_ref.size > 0 else 0.0

        if group_by == "regiao":
            ipl_field = "ipl_rg"
            ipl_label = "IPLRG"
            dens_intra_field = "densidade_intragrupo_rg"
            dens_inter_field = "densidade_intergrupo_rg"
            integration_field = "integracao_rg"
            homophily_field = "homofilia_rg"
            cohesion_field = "coesao_rg"
        elif group_by in ("nota", "nota_capes"):
            ipl_field = "ipl_nc"
            ipl_label = "IPLNC"
            dens_intra_field = "densidade_intragrupo_nc"
            dens_inter_field = "densidade_intergrupo_nc"
            integration_field = "integracao_nc"
            homophily_field = "homofilia_nc"
            cohesion_field = "coesao_nc"
        else:
            ipl_field = "ipl_ppg"
            ipl_label = "IPLPPG"
            dens_intra_field = "densidade_intragrupo_ppg"
            dens_inter_field = "densidade_intergrupo_ppg"
            integration_field = "integracao_ppg"
            homophily_field = "homofilia_ppg"
            cohesion_field = "coesao_ppg"

        ipl_mean = float(np.mean([it.get(ipl_field, it["centralidade_global"]) for it in items]))
        cent_mean = float(np.mean([it["centralidade_global"] for it in items]))
        perc_mean = float(np.mean([it["centralidade_percentil"] for it in items]))
        dens_mean = float(np.mean([it["densidade_local"] for it in items]))
        valid_intra_values = [it.get(dens_intra_field) for it in items if it.get(dens_intra_field) is not None]
        dens_intra_mean = float(np.mean(valid_intra_values)) if valid_intra_values else None
        valid_inter_values = [it.get(dens_inter_field) for it in items if it.get(dens_inter_field) is not None]
        dens_inter_mean = float(np.mean(valid_inter_values)) if valid_inter_values else None
        integ_mean = float(np.mean([it[integration_field] for it in items]))
        homo_mean = float(np.mean([it[homophily_field] for it in items]))
        cohesion = items[0].get(cohesion_field)

        nucleo_count = sum(1 for it in items if it.get("posicao_global_zona") == "nucleo")
        intermed_count = sum(1 for it in items if it.get("posicao_global_zona") == "intermediario")
        periferia_count = sum(1 for it in items if it.get("posicao_global_zona") == "periferia")

        pct_nucleo = round(nucleo_count / total_docs * 100.0, 2) if total_docs else 0.0
        pct_intermed = round(intermed_count / total_docs * 100.0, 2) if total_docs else 0.0
        pct_periferia = round(periferia_count / total_docs * 100.0, 2) if total_docs else 0.0

        counts = get_typology_counts([it["tipologia_quadrante"] for it in items])
        predominant_quadrant = max(counts, key=counts.get) if counts else "indeterminado"

        result.append(
            {
                "group_key": key,
                "total_docs": total_docs,
                "centralidade_media": round(cent_mean, 6),
                "centralidade_observada": round(sim_obs, 6),
                "centralidade_balanceada": round(sim_bal, 6),
                "centralidade_amostrada": round(sim_sub, 6),
                "ipl_medio": round(ipl_mean, 6),
                "ipl_label": ipl_label,
                "centralidade_percentil_medio": round(perc_mean, 2),
                "densidade_media": round(dens_mean, 6),
                "densidade_intragrupo_media": round(dens_intra_mean, 6) if dens_intra_mean is not None else None,
                "densidade_intergrupo_media": round(dens_inter_mean, 6) if dens_inter_mean is not None else None,
                "integracao_media": round(integ_mean, 6),
                "homofilia_media": round(homo_mean, 6),
                "coesao_interna": cohesion,
                "participacao_nucleo_global": pct_nucleo,
                "participacao_intermediario_global": pct_intermed,
                "participacao_periferia_global": pct_periferia,
                "quadrante_predominante": predominant_quadrant,
                "tipology_distribution": counts,
                "regiao": items[0].get("regiao"),
                "nota_capes": items[0].get("nota_capes"),
                "sigla_ppg": items[0].get("sigla_ppg"),
                "sigla_uni": items[0].get("sigla_uni"),
                "ppg": items[0].get("ppg"),
            }
        )

    _add_group_quadrants(result, threshold_method)
    result.sort(key=lambda x: x["centralidade_media"], reverse=True)
    return result


def get_topology_robustness_from_data(
    topo_data: Dict[str, Any],
    balance_by: str = "ppg",
) -> Dict[str, Any]:
    """Deriva robustness a partir de topo_data já computado."""
    metadata = topo_data.get("metadata") or []
    X = topo_data.get("vectors", np.array([]))

    if not metadata or (hasattr(X, "size") and X.size == 0):
        return {
            "balance_criterion": balance_by,
            "spearman_rank_correlation": 1.0,
            "stability_index": "ALTA",
            "centroid_drift": 0.0,
            "total_groups_analyzed": 0,
            "observed_vs_balanced_drift": [],
        }

    group_labels: List[str] = []
    for item in metadata:
        if balance_by == "regiao":
            group_labels.append(item["regiao"])
        elif balance_by == "nota":
            group_labels.append(item["nota_capes"])
        else:
            group_labels.append(item["ppg_key"])

    summary, group_comparisons = compare_observed_vs_balanced(X, group_labels)
    summary["balance_criterion"] = balance_by
    summary["observed_vs_balanced_drift"] = group_comparisons
    return summary


def get_topology_robustness_multicriteria_from_data(
    topo_data: Dict[str, Any],
) -> Dict[str, Any]:
    """Deriva multicriteria robustness a partir de topo_data já computado (sem 3× recompute)."""
    ppg_res = get_topology_robustness_from_data(topo_data, balance_by="ppg")
    regiao_res = get_topology_robustness_from_data(topo_data, balance_by="regiao")
    nota_res = get_topology_robustness_from_data(topo_data, balance_by="nota")

    return {
        "ppg": ppg_res,
        "regiao": regiao_res,
        "nota": nota_res,
        "multicriteria_summary": [
            {
                "criterion": "PPG",
                "criterion_label": "Por PPG",
                "groups_count": ppg_res.get("total_groups_analyzed", 0),
                "spearman_bal": ppg_res.get("spearman_rank_correlation", 1.0),
                "spearman_sub": ppg_res.get("spearman_subsampled_correlation", 1.0),
                "drift_bal": ppg_res.get("centroid_drift", 0.0),
                "drift_sub": ppg_res.get("subsampled_centroid_drift", 0.0),
                "stability": ppg_res.get("stability_index", "ALTA"),
            },
            {
                "criterion": "Região Geográfica",
                "criterion_label": "Por Região Geográfica",
                "groups_count": regiao_res.get("total_groups_analyzed", 0),
                "spearman_bal": regiao_res.get("spearman_rank_correlation", 1.0),
                "spearman_sub": regiao_res.get("spearman_subsampled_correlation", 1.0),
                "drift_bal": regiao_res.get("centroid_drift", 0.0),
                "drift_sub": regiao_res.get("subsampled_centroid_drift", 0.0),
                "stability": regiao_res.get("stability_index", "ALTA"),
            },
            {
                "criterion": "Nota CAPES",
                "criterion_label": "Por Nota CAPES",
                "groups_count": nota_res.get("total_groups_analyzed", 0),
                "spearman_bal": nota_res.get("spearman_rank_correlation", 1.0),
                "spearman_sub": nota_res.get("spearman_subsampled_correlation", 1.0),
                "drift_bal": nota_res.get("centroid_drift", 0.0),
                "drift_sub": nota_res.get("subsampled_centroid_drift", 0.0),
                "stability": nota_res.get("stability_index", "ALTA"),
            },
        ],
    }


@topology_cached
def get_topology_summary(
    db: Session,
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    threshold_method: str = "mean",
    university: Optional[str] = None,
    ppg: Optional[str] = None,
) -> Dict[str, Any]:
    topo_data = get_topology_data(
        db, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method, university=university, ppg=ppg
    )
    return get_topology_summary_from_data(topo_data, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method)


@topology_cached
def get_topology_groups(
    db: Session,
    group_by: str = "ppg",
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    threshold_method: str = "mean",
    university: Optional[str] = None,
    ppg: Optional[str] = None,
) -> List[Dict[str, Any]]:
    topo_data = get_topology_data(
        db, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method, university=university, ppg=ppg
    )
    return get_topology_groups_from_data(topo_data, group_by=group_by, threshold_method=threshold_method)


@topology_cached
def get_topology_robustness(
    db: Session,
    balance_by: str = "ppg",
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    threshold_method: str = "mean",
    university: Optional[str] = None,
    ppg: Optional[str] = None,
) -> Dict[str, Any]:
    topo_data = get_topology_data(
        db, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method, university=university, ppg=ppg
    )
    return get_topology_robustness_from_data(topo_data, balance_by=balance_by)


@topology_cached
def get_topology_robustness_multicriteria(
    db: Session,
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    threshold_method: str = "mean",
    university: Optional[str] = None,
    ppg: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Retorna o diagnóstico de estabilidade topológica para os 3 critérios de partição
    (PPG, Região Geográfica e Nota CAPES) simultaneamente.
    """
    topo_data = get_topology_data(
        db, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method, university=university, ppg=ppg
    )
    return get_topology_robustness_multicriteria_from_data(topo_data)
