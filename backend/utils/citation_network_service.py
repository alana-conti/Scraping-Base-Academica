"""
Módulo de serviço para geração de redes de citações bibliométricas:
1. Grafo Bipartido Misto: Trabalhos (Acervo) <-> Referências Citadas (com suporte a conexões tese-tese em linha vermelha mantendo esferas azuis)
2. Rede de Co-citação de Autores Canônicos (com opção de visualização total)
3. Rede de Acoplamento Bibliográfico de PPGs (com Índice de Jaccard)
4. Rede de Co-citação de Obras/Títulos
"""

import json
from collections import Counter
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from ..database import models


def Math_log_size(val: int) -> float:
    """Retorna um raio compacto entre 2.5 e 7.0 para evitar poluição visual."""
    import math
    if val <= 1:
        return 2.5
    return min(7.0, 2.5 + math.log2(val) * 0.9)


def build_citation_network(
    db: Session,
    network_type: str = "publication_reference_bipartite",
    limit_nodes: int = 100,
    refs_per_pub: int = 3,
    jaccard_threshold: float = 0.05,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
) -> Dict[str, Any]:

    if network_type == "publication_reference_bipartite":
        return _build_bipartite_publication_reference_network(
            db, limit_nodes=limit_nodes, refs_per_pub=refs_per_pub, ppg=ppg, university=university, region=region, start_year=start_year, end_year=end_year
        )
    elif network_type == "bibliographic_coupling_ppgs":
        return _build_ppg_bibliographic_coupling_network(
            db, jaccard_threshold=jaccard_threshold, limit_nodes=limit_nodes, region=region
        )
    elif network_type == "co_citation_works":
        return _build_co_citation_works_network(
            db, limit_nodes=limit_nodes, ppg=ppg, university=university, region=region
        )
    else:  # Default: co_citation_authors
        return _build_co_citation_authors_network(
            db, limit_nodes=limit_nodes, ppg=ppg, university=university, region=region
        )


def _build_bipartite_publication_reference_network(
    db: Session,
    limit_nodes: int = 25,
    refs_per_pub: int = 3,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Grafo Bipartido Misto:
    - Nós de Trabalhos do Acervo (type='publication', color='#6366f1' / azul)
    - Nós de Referências Citadas (type='reference', color='#10b981' / verde)
    - Conexão entre Teses/Dissertações: linha em VERMELHO (#ef4444), mantendo ambos os nós em Azul (#6366f1)
    """
    query = db.query(models.Publication).options(
        joinedload(models.Publication.cited_references).joinedload(models.CitedReference.authors),
        joinedload(models.Publication.ppg).joinedload(models.PPG.university)
    )

    if university:
        query = query.join(models.PPG).join(models.University).filter(
            models.or_(models.University.name.ilike(f"%{university}%"), models.University.acronym.ilike(f"%{university}%"))
        )
    if ppg:
        query = query.join(models.PPG).filter(models.PPG.nome_programa.ilike(f"%{ppg}%"))
    if region:
        query = query.join(models.PPG).join(models.University).filter(models.University.region.ilike(f"%{region}%"))
    if start_year:
        query = query.filter(models.Publication.ano >= start_year)
    if end_year:
        query = query.filter(models.Publication.ano <= end_year)

    pubs = query.all()

    # Mapeamento de títulos do acervo para identificar citações internas entre teses/dissertações
    acervo_titles = {}
    for p in pubs:
        if p.titulo:
            t_norm = p.titulo.strip().lower()
            if len(t_norm) > 10:
                acervo_titles[t_norm] = p

    # Seleciona as publicações com mais referências
    pub_ref_counts = [(p, len(p.cited_references)) for p in pubs if p.cited_references]
    pub_ref_counts.sort(key=lambda x: x[1], reverse=True)

    if not pub_ref_counts:
        return {"network_type": "publication_reference_bipartite", "nodes": [], "links": [], "total_nodes": 0, "total_links": 0}

    # Se limit_nodes > 0, limita o número de trabalhos exibidos. Se limit_nodes <= 0, exibe TODOS os trabalhos!
    if limit_nodes > 0:
        top_pubs = [p for p, _ in pub_ref_counts[:limit_nodes]]
    else:
        top_pubs = [p for p, _ in pub_ref_counts]

    nodes = []
    links = []
    added_node_ids = set()

    def add_pub_node(p):
        pub_node_id = f"pub_{p.id}"
        if pub_node_id not in added_node_ids:
            ppg_sigla = p.ppg.sigla if (p.ppg and p.ppg.sigla) else (p.ppg.nome_programa[:15] if (p.ppg and p.ppg.nome_programa) else "")
            uni_str = p.ppg.university.acronym if (p.ppg and p.ppg.university and p.ppg.university.acronym) else (p.ppg.university.name if (p.ppg and p.ppg.university and p.ppg.university.name) else "")
            ppg_display = f"{ppg_sigla} ({uni_str})" if (ppg_sigla and uni_str) else (ppg_sigla or uni_str or "PPG")

            nodes.append({
                "id": pub_node_id,
                "name": p.titulo,
                "autor": p.autor or "Não informado",
                "ano": p.ano or "N/A",
                "ppg": ppg_display,
                "type": "publication",
                "category": "Trabalho do Acervo",
                "val": 4.5,
                "color": "#6366f1",  # Azul / Índigo para TODOS os trabalhos do acervo
            })
            added_node_ids.add(pub_node_id)
        return pub_node_id

    # Garante que todos os trabalhos da amostra sejam adicionados
    for p in top_pubs:
        add_pub_node(p)

    added_link_pairs = set()

    # Adiciona referências e conexões
    for p in top_pubs:
        pub_node_id = f"pub_{p.id}"
        
        # Pega as primeiras refs_per_pub referências da publicação
        p_refs = p.cited_references[:refs_per_pub]

        for r in p_refs:
            ref_title_norm = (r.parsed_title or "").strip().lower()
            cited_internal_pub = acervo_titles.get(ref_title_norm)

            if cited_internal_pub and cited_internal_pub.id != p.id:
                # É CITAÇÃO INTERNA TRABALHO -> TRABALHO!
                # Esferas de ambos os trabalhos permanecem em Azul (#6366f1)
                cited_pub_node_id = add_pub_node(cited_internal_pub)

                pair_key = (pub_node_id, cited_pub_node_id)
                if pair_key not in added_link_pairs:
                    links.append({
                        "source": pub_node_id,
                        "target": cited_pub_node_id,
                        "type": "internal_citation",
                        "weight": 2.5,
                        "color": "#ef4444",  # VERMELHO para a linha de citação entre trabalhos
                    })
                    added_link_pairs.add(pair_key)
            else:
                # Referência bibliográfica externa regular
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

                pair_key = (pub_node_id, ref_node_id)
                if pair_key not in added_link_pairs:
                    links.append({
                        "source": pub_node_id,
                        "target": ref_node_id,
                        "type": "citing",
                        "weight": 1,
                        "color": "#cbd5e1",  # Cinza claro padrão
                    })
                    added_link_pairs.add(pair_key)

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
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Rede de Co-citação de Autores Canônicos com modularidade Louvain / Greedy Community.
    """
    refs_query = (
        db.query(models.CitedReference)
        .options(joinedload(models.CitedReference.authors), joinedload(models.CitedReference.publication))
        .join(models.cited_reference_authors, models.CitedReference.id == models.cited_reference_authors.c.cited_reference_id)
        .filter(models.cited_reference_authors.c.validation_need == 0)
    )

    if university or ppg or region:
        refs_query = refs_query.join(models.Publication).join(models.PPG).join(models.University)
        if university:
            refs_query = refs_query.filter(models.University.name.ilike(f"%{university}%"))
        if ppg:
            refs_query = refs_query.filter(models.PPG.nome_programa.ilike(f"%{ppg}%"))
        if region:
            refs_query = refs_query.filter(models.University.region.ilike(f"%{region}%"))

    refs = refs_query.distinct().all()

    pub_to_authors = {}
    author_counts = {}
    author_id_to_name = {}

    for r in refs:
        for author in r.authors:
            auth_id = author.id
            author_id_to_name[auth_id] = author.canonical_name
            author_counts[auth_id] = author_counts.get(auth_id, 0) + 1

            if r.publication_id not in pub_to_authors:
                pub_to_authors[r.publication_id] = set()
            pub_to_authors[r.publication_id].add(auth_id)

    co_citations = {}
    for pub_id, auth_set in pub_to_authors.items():
        auth_list = list(auth_set)
        for i in range(len(auth_list)):
            for j in range(i + 1, len(auth_list)):
                a1, a2 = auth_list[i], auth_list[j]
                if a1 > a2:
                    a1, a2 = a2, a1
                co_citations[(a1, a2)] = co_citations.get((a1, a2), 0) + 1

    sorted_authors = sorted(author_counts.keys(), key=lambda x: author_counts[x], reverse=True)
    if limit_nodes > 0:
        top_author_ids = sorted_authors[:limit_nodes]
    else:
        top_author_ids = sorted_authors

    top_author_set = set(top_author_ids)

    if not top_author_ids:
        return {"nodes": [], "links": [], "network_type": "co_citation_authors"}

    nodes = []
    links = []

    try:
        import networkx as nx
        from networkx.algorithms.community import greedy_modularity_communities

        G = nx.Graph()
        for (a1, a2), weight in co_citations.items():
            if a1 in top_author_set and a2 in top_author_set:
                G.add_edge(a1, a2, weight=weight)

        degree_centrality = nx.degree_centrality(G)
        try:
            betweenness_centrality = nx.betweenness_centrality(G, weight="weight")
        except Exception:
            betweenness_centrality = {}

        # Detecção de comunidades via modularidade
        communities = list(greedy_modularity_communities(G))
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

        for (a1, a2), weight in co_citations.items():
            if a1 in top_author_set and a2 in top_author_set:
                links.append({"source": str(a1), "target": str(a2), "weight": weight})

    except Exception:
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
        for (a1, a2), weight in co_citations.items():
            if a1 in top_author_set and a2 in top_author_set:
                links.append({"source": str(a1), "target": str(a2), "weight": weight})

    return {
        "network_type": "co_citation_authors",
        "nodes": nodes,
        "links": links,
        "total_nodes": len(nodes),
        "total_links": len(links),
    }


def _build_ppg_bibliographic_coupling_network(
    db: Session,
    jaccard_threshold: float = 0.05,
    limit_nodes: int = 50,
    region: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Grafo de Acoplamento Bibliográfico entre PPGs:
    - Nós: PPGs (type='ppg', color='#8b5cf6')
    - Arestas: Índice de Jaccard sobre o conjunto de referências citadas em comum.
    """
    query = db.query(
        models.PPG.id,
        models.PPG.nome_programa,
        models.PPG.sigla,
        models.University.acronym,
        models.University.name,
        models.University.region,
        models.CitedReference.id.label("ref_id")
    ).join(models.Publication, models.PPG.id == models.Publication.ppg_id)\
     .join(models.University, models.PPG.university_id == models.University.id)\
     .join(models.publication_cited_references, models.Publication.id == models.publication_cited_references.c.publication_id)\
     .join(models.CitedReference, models.publication_cited_references.c.cited_reference_id == models.CitedReference.id)

    if region:
        query = query.filter(models.University.region.ilike(f"%{region}%"))

    rows = query.all()

    ppg_refs = {}
    ppg_info = {}

    for ppg_id, nome, sigla, uni_acronym, uni_name, reg, ref_id in rows:
        key = ppg_id
        if key not in ppg_refs:
            ppg_refs[key] = set()
            uni_str = uni_acronym.strip() if (uni_acronym and uni_acronym.strip()) else (uni_name.strip() if (uni_name and uni_name.strip()) else "")
            sigla_clean = sigla.strip() if (sigla and sigla.strip()) else (nome[:15] if nome else "PPG")
            display_label = f"{sigla_clean} ({uni_str})" if (sigla_clean and uni_str) else (sigla_clean or uni_str or "PPG")
            ppg_info[key] = {
                "nome": nome,
                "sigla": sigla_clean,
                "universidade": uni_str,
                "display_label": display_label,
                "regiao": reg or "N/A",
            }
        ppg_refs[key].add(ref_id)

    # Ordena PPGs por volume de referências
    sorted_ppg_ids = sorted(ppg_refs.keys(), key=lambda k: len(ppg_refs[k]), reverse=True)
    if limit_nodes > 0:
        sorted_ppg_ids = sorted_ppg_ids[:limit_nodes]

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
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Grafo de Co-citação de Obras (Títulos de Referências).
    """
    refs_query = db.query(models.CitedReference).options(
        joinedload(models.CitedReference.authors),
        joinedload(models.CitedReference.publication)
    )

    if university or ppg or region:
        refs_query = refs_query.join(models.Publication).join(models.PPG).join(models.University)
        if university:
            refs_query = refs_query.filter(models.University.name.ilike(f"%{university}%"))
        if ppg:
            refs_query = refs_query.filter(models.PPG.nome_programa.ilike(f"%{ppg}%"))
        if region:
            refs_query = refs_query.filter(models.University.region.ilike(f"%{region}%"))

    refs = refs_query.all()

    pub_to_refs = {}
    ref_counts = Counter()
    ref_info = {}

    for r in refs:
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

        if r.publication_id not in pub_to_refs:
            pub_to_refs[r.publication_id] = set()
        pub_to_refs[r.publication_id].add(ref_id)

    co_citations = Counter()
    for pub_id, ref_set in pub_to_refs.items():
        ref_list = list(ref_set)
        for i in range(len(ref_list)):
            for j in range(i + 1, len(ref_list)):
                r1, r2 = ref_list[i], ref_list[j]
                if r1 > r2:
                    r1, r2 = r2, r1
                co_citations[(r1, r2)] += 1

    sorted_ref_ids = [r_id for r_id, _ in ref_counts.most_common()]
    if limit_nodes > 0:
        top_ref_ids = sorted_ref_ids[:limit_nodes]
    else:
        top_ref_ids = sorted_ref_ids

    top_ref_set = set(top_ref_ids)

    nodes = []
    links = []

    for r_id in top_ref_ids:
        info = ref_info[r_id]
        nodes.append({
            "id": f"work_{r_id}",
            "name": info["title"],
            "autor": info["author"],
            "ano": info["year"],
            "tipo": info["type"],
            "citations": ref_counts[r_id],
            "type": "work",
            "color": "#f59e0b",
            "val": Math_log_size(ref_counts[r_id]),
        })

    for (r1, r2), weight in co_citations.items():
        if r1 in top_ref_set and r2 in top_ref_set:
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
    }
