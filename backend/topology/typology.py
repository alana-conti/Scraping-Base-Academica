import numpy as np
from typing import List, Dict, Tuple, Any

QUADRANT_LABELS = {
    "Q1": "nucleo_consolidado",
    "Q2": "nucleo_heterogeneo",
    "Q3": "especialidade_consolidada",
    "Q4": "periferia_dispersa",
}


def classify_quadrants(
    centralities: np.ndarray, densities: np.ndarray, method: str = "mean"
) -> Tuple[List[str], Dict[str, Any]]:
    """
    Classifica documentos ou grupos nos 4 Quadrantes da Tipologia:
    - Q1: Centralidade Alta + Densidade Alta (Núcleo Consolidado)
    - Q2: Centralidade Alta + Densidade Baixa (Núcleo Heterogêneo)
    - Q3: Centralidade Baixa + Densidade Alta (Especialidade Consolidada)
    - Q4: Centralidade Baixa + Densidade Baixa (Periferia Dispersa)

    Retorna (lista_de_quadrantes, dicionario_de_limiares).
    """
    if centralities.size == 0 or densities.size == 0 or len(centralities) != len(densities):
        return [], {"threshold_centrality": 0.0, "threshold_density": 0.0}

    if method == "mean":
        thresh_cent = float(np.mean(centralities))
        thresh_dens = float(np.mean(densities))
    else:  # median
        thresh_cent = float(np.median(centralities))
        thresh_dens = float(np.median(densities))

    labels = []
    for cent, dens in zip(centralities, densities):
        if cent >= thresh_cent and dens >= thresh_dens:
            labels.append(QUADRANT_LABELS["Q1"])
        elif cent >= thresh_cent and dens < thresh_dens:
            labels.append(QUADRANT_LABELS["Q2"])
        elif cent < thresh_cent and dens >= thresh_dens:
            labels.append(QUADRANT_LABELS["Q3"])
        else:
            labels.append(QUADRANT_LABELS["Q4"])

    thresholds = {
        "threshold_centrality": round(thresh_cent, 6),
        "threshold_density": round(thresh_dens, 6),
        "method_used": method,
    }

    return labels, thresholds


def get_typology_counts(quadrant_labels: List[str]) -> Dict[str, int]:
    """
    Retorna a contagem de elementos em cada um dos 4 quadrantes.
    """
    counts = {
        QUADRANT_LABELS["Q1"]: 0,
        QUADRANT_LABELS["Q2"]: 0,
        QUADRANT_LABELS["Q3"]: 0,
        QUADRANT_LABELS["Q4"]: 0,
    }

    for label in quadrant_labels:
        if label in counts:
            counts[label] += 1

    return counts
