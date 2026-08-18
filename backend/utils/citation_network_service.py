"""
Módulo de serviço para geração de redes de citações bibliométricas:
1. Grafo Bipartido Misto: Trabalhos (Acervo) <-> Referências Citadas (com suporte a citações internas Trabalho -> Trabalho em coral)
2. Rede de Co-citação de Autores Canônicos (com modularidade Louvain)
3. Rede de Acoplamento Bibliográfico de PPGs (com Índice de Jaccard e filtro de clareza)
4. Rede de Co-citação de Obras/Títulos
"""

import json
import math
from collections import Counter
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, or_

from ..database import models

# Cache em memória com política de tamanho máximo para respostas ultrarrápidas (< 10ms)
NETWORK_CACHE_STORE: Dict[Any, Dict[str, Any]] = {}
MAX_CACHE_ITEMS = 150
LOUVAIN_RESOLUTION = 1.0
LOUVAIN_SEED = 42

WORK_TYPE_COLORS = {
    "Livro": "#f59e0b",
    "Artigo de Periódico": "#3b82f6",
    "Capítulo de Livro": "#8b5cf6",
    "Dissertação/Tese": "#14b8a6",
    "Trabalho em Congresso/Anais": "#f43f5e",
    "Outros": "#64748b",
}


def invalidate_citation_network_cache() -> None:
    """Remove respostas calculadas antes de uma importação ou curadoria."""
    NETWORK_CACHE_STORE.clear()


def _get_citation_events(
    db: Session,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
) -> List[tuple]:
    """Retorna uma linha para cada ocorrência publicação citante → referência.

    A tabela N:M é a fonte de verdade. O ``coalesce`` mantém a leitura de
    referências legadas que ainda possuem apenas ``CitedReference.publication_id``.
    """
    citing_publication_id = func.coalesce(
        models.publication_cited_references.c.publication_id,
        models.CitedReference.publication_id,
    )
    query = (
        db.query(models.CitedReference, models.Publication)
        .outerjoin(
            models.publication_cited_references,
            models.CitedReference.id
            == models.publication_cited_references.c.cited_reference_id,
        )
        .join(models.Publication, models.Publication.id == citing_publication_id)
        .options(
            joinedload(models.CitedReference.authors),
            joinedload(models.Publication.ppg).joinedload(models.PPG.university),
        )
    )

    if ppg or university or region:
        query = query.join(models.Publication.ppg).join(models.PPG.university)
    if ppg:
        query = query.filter(models.PPG.nome_programa.ilike(f"%{ppg}%"))
    if university:
        query = query.filter(
            or_(
                models.University.name.ilike(f"%{university}%"),
                models.University.acronym.ilike(f"%{university}%"),
            )
        )
    if region:
        query = query.filter(models.University.region.ilike(f"%{region}%"))
    if start_year:
        query = query.filter(models.Publication.ano >= start_year)
    if end_year:
        query = query.filter(models.Publication.ano <= end_year)

    return query.all()


def _get_scoped_publications(
    db: Session,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
) -> List[models.Publication]:
    """Publicações elegíveis para a rede, inclusive as que ainda não citam obras."""
    query = db.query(models.Publication).options(
        joinedload(models.Publication.ppg).joinedload(models.PPG.university)
    )
    if ppg or university or region:
        query = query.join(models.Publication.ppg).join(models.PPG.university)
    if ppg:
        query = query.filter(models.PPG.nome_programa.ilike(f"%{ppg}%"))
    if university:
        query = query.filter(
            or_(
                models.University.name.ilike(f"%{university}%"),
                models.University.acronym.ilike(f"%{university}%"),
            )
        )
    if region:
        query = query.filter(models.University.region.ilike(f"%{region}%"))
    if start_year:
        query = query.filter(models.Publication.ano >= start_year)
    if end_year:
        query = query.filter(models.Publication.ano <= end_year)
    return query.all()


def build_citation_network(
    db: Session,
    network_type: str = "publication_reference_bipartite",
    limit_nodes: int = 100,
    refs_per_pub: int = 5,
    jaccard_threshold: float = 0.05,
    min_co_citation: int = 1,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
) -> Dict[str, Any]:

    cache_key = (
        id(db.get_bind().pool),
        network_type,
        limit_nodes,
        refs_per_pub,
        round(float(jaccard_threshold or 0.0), 3),
        max(1, int(min_co_citation or 1)),
        (ppg or "").strip().lower(),
        (university or "").strip().lower(),
        (region or "").strip().lower(),
        start_year,
        end_year,
    )

    if cache_key in NETWORK_CACHE_STORE:
        return NETWORK_CACHE_STORE[cache_key]

    if network_type == "publication_reference_bipartite":
        res = _build_bipartite_publication_reference_network(
            db, limit_nodes=limit_nodes, refs_per_pub=refs_per_pub, ppg=ppg, university=university, region=region, start_year=start_year, end_year=end_year
        )
    elif network_type == "bibliographic_coupling_ppgs":
        res = _build_ppg_bibliographic_coupling_network(
            db,
            jaccard_threshold=jaccard_threshold,
            limit_nodes=limit_nodes,
            ppg=ppg,
            university=university,
            region=region,
            start_year=start_year,
            end_year=end_year,
        )
    elif network_type == "co_citation_works":
        res = _build_co_citation_works_network(
            db,
            limit_nodes=limit_nodes,
            min_co_citation=min_co_citation,
            ppg=ppg,
            university=university,
            region=region,
        )
    else:  # Default: co_citation_authors
        res = _build_co_citation_authors_network(
            db,
            limit_nodes=limit_nodes,
            min_co_citation=min_co_citation,
            ppg=ppg,
            university=university,
            region=region,
        )

    if len(NETWORK_CACHE_STORE) >= MAX_CACHE_ITEMS:
        # Evict oldest key
        first_key = next(iter(NETWORK_CACHE_STORE))
        del NETWORK_CACHE_STORE[first_key]

    NETWORK_CACHE_STORE[cache_key] = res
    return res


def _build_bipartite_publication_reference_network(
    db: Session,
    limit_nodes: int = 50,
    refs_per_pub: int = 5,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Grafo Bipartido Misto:
    - Nós de Trabalhos do Acervo (type='publication', color='#6366f1' - Azul/Índigo)
    - Nós de Referências Citadas (type='reference', color='#10b981' - Verde)
    - Arestas de Citação Direta Interna entre Teses/Dissertações (type='internal_citation', color='#ef4444' - Vermelho),
      com AMBOS os trabalhos mantendo a cor azul da esfera.
    """
    events = _get_citation_events(
        db, ppg, university, region, start_year, end_year
    )
    pub_to_refs = {}
    for ref, publication in events:
        pub_to_refs.setdefault(publication.id, {})[ref.id] = ref

    pubs = _get_scoped_publications(
        db, ppg, university, region, start_year, end_year
    )

    # Mapeamento de títulos do acervo para identificar citações internas entre teses
    acervo_titles = {}
    for p in pubs:
        if p.titulo:
            t_norm = p.titulo.strip().lower()
            if len(t_norm) > 10:
                acervo_titles[t_norm] = p

    # Seleciona as publicações com mais referências
    pub_ref_counts = [
        (publication, len(pub_to_refs[publication.id]))
        for publication in pubs
        if pub_to_refs.get(publication.id)
    ]
    pub_ref_counts.sort(key=lambda x: x[1], reverse=True)

    if not pub_ref_counts:
        return {"network_type": "publication_reference_bipartite", "nodes": [], "links": [], "total_nodes": 0, "total_links": 0}

    # Limita publicações apenas se limit_nodes for especificado e menor que 9999
    if limit_nodes > 0 and limit_nodes < 9999:
        top_pubs = [p for p, _ in pub_ref_counts[:limit_nodes]]
    else:
        top_pubs = [p for p, _ in pub_ref_counts]

    nodes = []
    links = []
    added_node_ids = set()

    def _get_ppg_display(p_obj):
        ppg_sigla = p_obj.ppg.sigla if (p_obj.ppg and p_obj.ppg.sigla) else (p_obj.ppg.nome_programa[:15] if (p_obj.ppg and p_obj.ppg.nome_programa) else "")
        uni_str = p_obj.ppg.university.acronym if (p_obj.ppg and p_obj.ppg.university and p_obj.ppg.university.acronym) else (p_obj.ppg.university.name if (p_obj.ppg and p_obj.ppg.university and p_obj.ppg.university.name) else "")
        return f"{ppg_sigla} ({uni_str})" if (ppg_sigla and uni_str) else (ppg_sigla or uni_str or "PPG")

    # Garante a adição de nós de trabalhos do acervo
    for p in top_pubs:
        pub_node_id = f"pub_{p.id}"
        if pub_node_id not in added_node_ids:
            nodes.append({
                "id": pub_node_id,
                "name": p.titulo,
                "autor": p.autor or "Não informado",
                "ano": p.ano or "N/A",
                "ppg": _get_ppg_display(p),
                "type": "publication",
                "category": "Trabalho do Acervo",
                "val": 4.5,
                "color": "#6366f1",  # Azul/Índigo padrão para trabalhos do acervo
            })
            added_node_ids.add(pub_node_id)

    # Processa referências por publicação (refs_per_pub)
    for p in top_pubs:
        pub_node_id = f"pub_{p.id}"

        # Seleciona refs_per_pub referências para esta publicação
        ordered_refs = sorted(pub_to_refs[p.id].values(), key=lambda ref: ref.id)
        if refs_per_pub > 0 and refs_per_pub < 999:
            p_refs = ordered_refs[:refs_per_pub]
        else:
            p_refs = ordered_refs

        for r in p_refs:
            ref_title_norm = (r.parsed_title or "").strip().lower()
            cited_internal_pub = acervo_titles.get(ref_title_norm)

            # Se for citação interna entre trabalhos do acervo (Tese Cita Tese)
            if cited_internal_pub and cited_internal_pub.id != p.id:
                target_pub_id = f"pub_{cited_internal_pub.id}"

                # Garante que o trabalho citado também esteja presente como esfera AZUL
                if target_pub_id not in added_node_ids:
                    nodes.append({
                        "id": target_pub_id,
                        "name": cited_internal_pub.titulo,
                        "autor": cited_internal_pub.autor or "Não informado",
                        "ano": cited_internal_pub.ano or "N/A",
                        "ppg": _get_ppg_display(cited_internal_pub),
                        "type": "publication",
                        "category": "Trabalho do Acervo",
                        "val": 4.5,
                        "color": "#6366f1",  # Azul/Índigo padrão para ambos os trabalhos
                    })
                    added_node_ids.add(target_pub_id)

                # Liga os dois trabalhos diretamente por uma linha VERMELHA (#ef4444)
                links.append({
                    "source": pub_node_id,
                    "target": target_pub_id,
                    "type": "internal_citation",
                    "weight": 2,
                    "color": "#ef4444",  # Traço vermelho para interligar trabalhos
                })
            else:
                # Referência bibliográfica externa (Esfera VERDE)
                ref_node_id = f"ref_{r.id}"
                if ref_node_id not in added_node_ids:
                    first_author = r.authors[0].canonical_name if r.authors else "N/A"
                    nodes.append({
                        "id": ref_node_id,
                        "name": r.parsed_title or r.raw_text[:60],
                        "autor": first_author,
                        "ano": r.parsed_year or "N/A",
                        "type": "reference",
                        "category": "Referência Citada",
                        "val": 3.2,
                        "color": "#10b981",  # Verde para referências externas
                    })
                    added_node_ids.add(ref_node_id)

                links.append({
                    "source": pub_node_id,
                    "target": ref_node_id,
                    "type": "citing",
                    "weight": 1,
                    "color": "#cbd5e1",
                })

    return {
        "network_type": "publication_reference_bipartite",
        "nodes": nodes,
        "links": links,
        "total_nodes": len(nodes),
        "total_links": len(links),
    }


def _build_co_citation_authors_network(
    db: Session,
    limit_nodes: int = 100,
    min_co_citation: int = 1,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Rede de Co-citação de Autores Canônicos com comunidades Louvain ponderadas.
    """
    events = _get_citation_events(db, ppg, university, region)
    reference_ids = {ref.id for ref, _ in events}
    approved_author_ids_by_reference = {}
    if reference_ids:
        author_links = db.execute(
            models.cited_reference_authors.select().where(
                models.cited_reference_authors.c.cited_reference_id.in_(reference_ids),
                models.cited_reference_authors.c.validation_need == 0,
            )
        ).mappings().all()
        for link in author_links:
            approved_author_ids_by_reference.setdefault(
                link["cited_reference_id"], set()
            ).add(link["canonical_author_id"])

    pub_to_authors = {}
    author_counts = {}
    author_id_to_name = {}

    for r, publication in events:
        approved_ids = approved_author_ids_by_reference.get(r.id, set())
        for author in r.authors:
            if author.id not in approved_ids:
                continue
            auth_id = author.id
            author_id_to_name[auth_id] = author.canonical_name
            author_counts[auth_id] = author_counts.get(auth_id, 0) + 1

            pub_to_authors.setdefault(publication.id, set()).add(auth_id)

    co_citations = {}
    for pub_id, auth_set in pub_to_authors.items():
        auth_list = list(auth_set)
        for i in range(len(auth_list)):
            for j in range(i + 1, len(auth_list)):
                a1, a2 = auth_list[i], auth_list[j]
                if a1 > a2:
                    a1, a2 = a2, a1
                co_citations[(a1, a2)] = co_citations.get((a1, a2), 0) + 1

    min_co_citation = max(1, int(min_co_citation or 1))
    sorted_author_ids = sorted(author_counts.keys(), key=lambda x: author_counts[x], reverse=True)
    if limit_nodes > 0 and limit_nodes < 9999:
        top_author_ids = sorted_author_ids[:limit_nodes]
    else:
        top_author_ids = sorted_author_ids

    top_author_set = set(top_author_ids)

    if not top_author_ids:
        return {"nodes": [], "links": [], "network_type": "co_citation_authors"}

    overview_mode = limit_nodes >= 9999
    visible_co_citations = {
        pair: weight
        for pair, weight in co_citations.items()
        if (
            pair[0] in top_author_set
            and pair[1] in top_author_set
            and weight >= min_co_citation
        )
    }
    nodes = []
    links = []

    if overview_mode:
        # A visão geral privilegia cobertura e resposta: evita centralidade e
        # modularidade exatas, que ficam caras para milhares de autores.
        degree_counts = {author_id: 0 for author_id in top_author_ids}
        for (a1, a2), _weight in visible_co_citations.items():
            degree_counts[a1] += 1
            degree_counts[a2] += 1

        golden_angle = math.pi * (3 - math.sqrt(5))
        for idx, auth_id in enumerate(top_author_ids):
            radius = 7 * math.sqrt(idx)
            angle = idx * golden_angle
            nodes.append({
                "id": str(auth_id),
                "name": author_id_to_name[auth_id],
                "citations": author_counts[auth_id],
                "degree": round(
                    degree_counts[auth_id] / max(1, len(top_author_ids) - 1), 5
                ),
                "community": None,
                "color": "#64748b",
                "type": "author",
                "val": Math_log_size(author_counts[auth_id]),
                "x": round(radius * math.cos(angle), 2),
                "y": round(radius * math.sin(angle), 2),
            })
        links = [
            {"source": str(a1), "target": str(a2), "weight": weight}
            for (a1, a2), weight in visible_co_citations.items()
        ]
        return {
            "network_type": "co_citation_authors",
            "nodes": nodes,
            "links": links,
            "total_nodes": len(nodes),
            "total_links": len(links),
            "performance_mode": "overview",
            "min_co_citation": min_co_citation,
            "community_metadata": {
                "algorithm": "not_calculated",
                "reason": "overview_mode",
            },
        }

    community_metadata = {
        "algorithm": "louvain",
        "resolution": LOUVAIN_RESOLUTION,
        "seed": LOUVAIN_SEED,
        "modularity": 0.0,
    }

    try:
        import networkx as nx

        G = nx.Graph()
        G.add_nodes_from(top_author_ids)
        for (a1, a2), weight in visible_co_citations.items():
            G.add_edge(a1, a2, weight=weight)

        degree_centrality = nx.degree_centrality(G)
        try:
            betweenness_centrality = nx.betweenness_centrality(G, weight="weight")
        except Exception:
            betweenness_centrality = {}

        # Louvain ponderado: a semente fixa torna a partição reprodutível.
        if G.number_of_edges() > 0:
            communities = list(nx.community.louvain_communities(
                G,
                weight="weight",
                resolution=LOUVAIN_RESOLUTION,
                seed=LOUVAIN_SEED,
            ))
            communities.sort(key=lambda community: (-len(community), min(community)))
            community_metadata["modularity"] = round(float(nx.community.modularity(
                G,
                communities,
                weight="weight",
                resolution=LOUVAIN_RESOLUTION,
            )), 5)
        else:
            communities = [{auth_id} for auth_id in top_author_ids]

        community_map = {}
        cluster_colors = ["#6366f1", "#10b981", "#f59e0b", "#ec4899", "#8b5cf6", "#06b6d4", "#f97316"]
        for comm_idx, comm in enumerate(communities):
            for auth_id in comm:
                community_map[auth_id] = comm_idx

        for auth_id in top_author_ids:
            c_id = community_map.get(auth_id, 0)
            color = cluster_colors[c_id % len(cluster_colors)]

            nodes.append({
                "id": str(auth_id),
                "name": author_id_to_name[auth_id],
                "citations": author_counts[auth_id],
                "degree": float(degree_centrality.get(auth_id, 0.0)),
                "betweenness": float(betweenness_centrality.get(auth_id, 0.0)),
                "community": c_id,
                "color": color,
                "type": "author",
                "val": Math_log_size(author_counts[auth_id]),
            })

        for (a1, a2), weight in visible_co_citations.items():
            links.append({"source": str(a1), "target": str(a2), "weight": weight})

    except Exception:
        community_metadata = {
            "algorithm": "unavailable",
            "resolution": LOUVAIN_RESOLUTION,
            "seed": LOUVAIN_SEED,
            "modularity": None,
        }
        for auth_id in top_author_ids:
            nodes.append({
                "id": str(auth_id),
                "name": author_id_to_name[auth_id],
                "citations": author_counts[auth_id],
                "degree": 0.0,
                "betweenness": 0.0,
                "type": "author",
                "val": 4,
            })
        for (a1, a2), weight in visible_co_citations.items():
            links.append({"source": str(a1), "target": str(a2), "weight": weight})

    return {
        "network_type": "co_citation_authors",
        "nodes": nodes,
        "links": links,
        "total_nodes": len(nodes),
        "total_links": len(links),
        "performance_mode": "standard",
        "min_co_citation": min_co_citation,
        "community_metadata": community_metadata,
    }


def _build_ppg_bibliographic_coupling_network(
    db: Session,
    jaccard_threshold: float = 0.05,
    limit_nodes: int = 50,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Grafo de Acoplamento Bibliográfico entre PPGs:
    - Nós: PPGs (type='ppg', color='#8b5cf6')
    - Arestas: Índice de Jaccard sobre o conjunto de referências citadas em comum.
    """
    events = _get_citation_events(
        db, ppg, university, region, start_year, end_year
    )

    ppg_refs = {}
    ppg_info = {}

    for ref, publication in events:
        if not publication.ppg:
            continue
        ppg_obj = publication.ppg
        university_obj = ppg_obj.university
        key = ppg_obj.id
        if key not in ppg_refs:
            ppg_refs[key] = set()
            uni_str = (
                university_obj.acronym.strip()
                if university_obj and university_obj.acronym and university_obj.acronym.strip()
                else (university_obj.name.strip() if university_obj and university_obj.name else "")
            )
            sigla_clean = (
                ppg_obj.sigla.strip()
                if ppg_obj.sigla and ppg_obj.sigla.strip()
                else (ppg_obj.nome_programa[:15] if ppg_obj.nome_programa else "PPG")
            )
            display_label = f"{sigla_clean} ({uni_str})" if (sigla_clean and uni_str) else (sigla_clean or uni_str or "PPG")
            ppg_info[key] = {
                "nome": ppg_obj.nome_programa,
                "sigla": sigla_clean,
                "universidade": uni_str,
                "display_label": display_label,
                "regiao": university_obj.region if university_obj and university_obj.region else "N/A",
            }
        ppg_refs[key].add(ref.id)

    # Ordena PPGs por volume de referências
    all_ppg_ids = sorted(ppg_refs.keys(), key=lambda k: len(ppg_refs[k]), reverse=True)
    if limit_nodes > 0 and limit_nodes < 9999:
        sorted_ppg_ids = all_ppg_ids[:limit_nodes]
    else:
        sorted_ppg_ids = all_ppg_ids

    sorted_ppg_set = set(sorted_ppg_ids)

    nodes = []
    links = []

    for ppg_id in sorted_ppg_ids:
        info = ppg_info[ppg_id]
        nodes.append({
            "id": f"ppg_{ppg_id}",
            "name": info["display_label"],
            "full_name": info["nome"],
            "regiao": info["regiao"],
            "total_refs": len(ppg_refs[ppg_id]),
            "type": "ppg",
            "color": "#8b5cf6",
            "val": Math_log_size(len(ppg_refs[ppg_id])),
        })

    # Calcula similaridade de Jaccard entre pares de PPGs
    ppg_list = list(sorted_ppg_set)
    for i in range(len(ppg_list)):
        for j in range(i + 1, len(ppg_list)):
            p1, p2 = ppg_list[i], ppg_list[j]
            set1, set2 = ppg_refs[p1], ppg_refs[p2]
            intersection = len(set1.intersection(set2))
            if intersection == 0:
                continue

            union = len(set1.union(set2))
            jaccard = round(intersection / union, 4) if union > 0 else 0.0

            if jaccard >= jaccard_threshold:
                links.append({
                    "source": f"ppg_{p1}",
                    "target": f"ppg_{p2}",
                    "weight": intersection,
                    "jaccard": jaccard,
                    "label": f"Jaccard: {jaccard:.2f}",
                })

    return {
        "network_type": "bibliographic_coupling_ppgs",
        "nodes": nodes,
        "links": links,
        "total_nodes": len(nodes),
        "total_links": len(links),
    }


def _build_co_citation_works_network(
    db: Session,
    limit_nodes: int = 100,
    min_co_citation: int = 1,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Grafo de Co-citação de Obras (Títulos de Referências).
    """
    events = _get_citation_events(db, ppg, university, region)

    pub_to_refs = {}
    ref_counts = Counter()
    ref_info = {}

    for r, publication in events:
        if not r.parsed_title or len(r.parsed_title.strip()) < 5:
            continue

        ref_id = r.id
        title = r.parsed_title.strip()
        ref_counts[ref_id] += 1
        first_author = r.authors[0].canonical_name if r.authors else "N/A"

        ref_info[ref_id] = {
            "title": title,
            "author": first_author,
            "year": r.parsed_year or "N/A",
            "type": r.publication_type or "Outros",
        }

        pub_to_refs.setdefault(publication.id, set()).add(ref_id)

    if limit_nodes > 0 and limit_nodes < 9999:
        top_ref_ids = [r_id for r_id, _ in ref_counts.most_common(limit_nodes)]
    else:
        top_ref_ids = [r_id for r_id, _ in ref_counts.most_common()]

    top_ref_set = set(top_ref_ids)

    co_occurrences = {}
    for pub_id, r_set in pub_to_refs.items():
        r_list = list(r_set)
        for i in range(len(r_list)):
            for j in range(i + 1, len(r_list)):
                r1, r2 = r_list[i], r_list[j]
                if r1 > r2:
                    r1, r2 = r2, r1
                co_occurrences[(r1, r2)] = co_occurrences.get((r1, r2), 0) + 1

    min_co_citation = max(1, int(min_co_citation or 1))
    overview_mode = limit_nodes >= 9999
    visible_co_occurrences = {
        pair: weight
        for pair, weight in co_occurrences.items()
        if (
            pair[0] in top_ref_set
            and pair[1] in top_ref_set
            and (not overview_mode or weight >= min_co_citation)
        )
    }

    nodes = []
    links = []

    degree_counts = {ref_id: 0 for ref_id in top_ref_ids}
    if overview_mode:
        for (r1, r2), _weight in visible_co_occurrences.items():
            degree_counts[r1] += 1
            degree_counts[r2] += 1

    golden_angle = math.pi * (3 - math.sqrt(5))

    for idx, r_id in enumerate(top_ref_ids):
        info = ref_info[r_id]
        node = {
            "id": f"work_{r_id}",
            "name": info["title"],
            "autor": info["author"],
            "ano": info["year"],
            "pub_type": info["type"],
            "citations": ref_counts[r_id],
            "type": "work",
            "color": WORK_TYPE_COLORS.get(info["type"], WORK_TYPE_COLORS["Outros"]),
            "val": Math_log_size(ref_counts[r_id]),
        }
        if overview_mode:
            # Com todos os títulos, a disposição determinística evita que o
            # navegador inicie a simulação de forças para milhares de nós.
            radius = 7 * math.sqrt(idx)
            angle = idx * golden_angle
            node.update({
                "degree": round(
                    degree_counts[r_id] / max(1, len(top_ref_ids) - 1), 5
                ),
                "x": round(radius * math.cos(angle), 2),
                "y": round(radius * math.sin(angle), 2),
            })
        nodes.append(node)

    for (r1, r2), weight in visible_co_occurrences.items():
        links.append({
            "source": f"work_{r1}",
            "target": f"work_{r2}",
            "weight": weight,
        })

    return {
        "network_type": "co_citation_works",
        "nodes": nodes,
        "links": links,
        "total_nodes": len(nodes),
        "total_links": len(links),
        "performance_mode": "overview" if overview_mode else "standard",
        "min_co_citation": min_co_citation,
    }


def export_citation_network_gexf(network_data: Dict[str, Any]) -> str:
    """
    Exporta a rede em formato GEXF XML para importação no Gephi / VOSviewer.
    """
    nodes = network_data.get("nodes", [])
    links = network_data.get("links", [])
    net_type = network_data.get("network_type", "network")

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gexf xmlns="http://www.gexf.net/1.2draft" version="1.2">',
        '  <meta lastmodifieddate="2026-08-17">',
        f'    <creator>Scraping-Base-Academica - {net_type}</creator>',
        '    <description>Rede Cientométrica de Referências</description>',
        '  </meta>',
        '  <graph mode="static" defaultedgetype="undirected">',
        '    <nodes>',
    ]

    for n in nodes:
        node_id = n.get("id", "")
        label = n.get("name", "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        lines.append(f'      <node id="{node_id}" label="{label}" />')

    lines.append('    </nodes>')
    lines.append('    <edges>')

    for i, link in enumerate(links):
        source = link.get("source", "")
        target = link.get("target", "")
        weight = link.get("weight", 1)
        lines.append(f'      <edge id="{i}" source="{source}" target="{target}" weight="{weight}" />')

    lines.append('    </edges>')
    lines.append('  </graph>')
    lines.append('</gexf>')

    return "\n".join(lines)


def Math_log_size(count: int) -> float:
    import math
    return float(max(2.5, min(7.0, round(math.log2(count + 1) * 1.8 + 2.0, 2))))
