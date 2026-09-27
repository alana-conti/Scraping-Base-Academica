import sys
import os
import json
# pyrefly: ignore [missing-import]
import numpy as np
import matplotlib.pyplot as plt
import networkx as nx
from sklearn.metrics.pairwise import cosine_similarity

# Adicionar a raiz do projeto ao sys.path para importações locais
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.database import connection, models
from sqlalchemy.orm import Session, joinedload

def calculate_metrics(db: Session, group_by="ppg", engine="tfidf", dataset="completo"):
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
        .join(models.PPG)
    )

    results = query.all()

    group_vectors = {}
    group_info = {}
    from backend.vectorstore import store as _vs

    try:
        vec_map = _vs.resolve_vectors(
            db, dataset=dataset, engine=engine,
            publication_ids=[r.publication_id for r in results],
        )
    except Exception:
        vec_map = None
    for r in results:
        if vec_map is not None:
            v = vec_map.get(r.publication_id)
        elif engine == "tfidf":
            raw = (
                getattr(r, "vetorizacao_tf_idf_2gram", None)
                if dataset == "pares"
                else getattr(r, "vetorizacao_tf_idf", None)
            )
            v = None
            if raw:
                try:
                    import json as _json

                    v = _json.loads(raw)
                except Exception:
                    v = None
        else:
            raw = getattr(r, "embeddings_ia", None)
            v = None
            if raw:
                try:
                    import json as _json

                    v = _json.loads(raw)
                except Exception:
                    v = None

        if v is not None and r.publication and r.publication.ppg:
            try:
                uni_name = (
                    r.publication.ppg.university.acronym
                    if r.publication.ppg.university
                    and r.publication.ppg.university.acronym
                    else (
                        r.publication.ppg.university.name
                        if r.publication.ppg.university
                        else "N/A"
                    )
                )
                ppg_sigla = (
                    r.publication.ppg.sigla if r.publication.ppg.sigla else "N/A"
                )
                regiao = (
                    r.publication.ppg.university.region
                    if r.publication.ppg.university and r.publication.ppg.university.region
                    else "N/A"
                )
                nota = (
                    str(r.publication.ppg.nota_capes)
                    if r.publication.ppg.nota_capes
                    else "N/A"
                )

                if group_by == "regiao":
                    group_key = regiao
                    full_name = f"Região {regiao}" if regiao != "N/A" else "Região Desconhecida"
                elif group_by == "nota":
                    group_key = f"Nota {nota}" if nota != "N/A" else "Sem Nota"
                    full_name = f"Programas Nota CAPES {nota}" if nota != "N/A" else "Sem Nota CAPES"
                else:  # "ppg"
                    group_key = f"{ppg_sigla}/{uni_name}"
                    full_name = r.publication.ppg.nome_programa

                if group_key not in group_vectors:
                    group_vectors[group_key] = []
                    group_info[group_key] = {
                        "name": group_key,
                        "full_name": full_name,
                        "group": uni_name if group_by == "ppg" else (regiao if group_by == "regiao" else nota),
                        "nota": nota,
                        "regiao": regiao,
                    }
                group_vectors[group_key].append(v)
            except:
                continue

    centroids = []
    group_names = []
    group_sizes = []

    sorted_group_keys = sorted(group_vectors.keys())
    for key in sorted_group_keys:
        vectors = group_vectors[key]
        X = np.array(vectors)
        centroid = np.mean(X, axis=0)
        centroids.append(centroid)
        group_names.append(key)
        group_sizes.append(len(vectors))

    if not centroids:
        return None

    centroids_matrix = np.array(centroids)
    sim_matrix = cosine_similarity(centroids_matrix)

    return {
        "names": group_names,
        "sizes": group_sizes,
        "matrix": sim_matrix,
        "info": group_info
    }

def generate_and_save_graphs():
    # Cores Oficiais da Identidade Visual do Projeto
    region_colors = {
        'NORTE': '#0055d4',       # Azul Real
        'NORDESTE': '#ff8c00',    # Laranja
        'CENTRO-OESTE': '#00a86b',# Verde Esmeralda
        'SUDESTE': '#d11141',     # Vermelho Carmim
        'SUL': '#6a0dad',          # Roxo Real
        'N/A': '#d1d5db'
    }

    nota_colors = {
        '3': '#8bc34a',
        '4': '#03a9f4',
        '5': '#ffc107',
        '6': '#e91e63',
        '7': '#9c27b0',
        'N/A': '#d1d5db'
    }

    output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "graficos_exportados")
    os.makedirs(output_dir, exist_ok=True)
    print(f"Diretório de exportação: {output_dir}")

    db = connection.SessionLocal()
    try:
        # Definimos os 4 modos de exportação para cobrir todos os filtros necessários
        export_configs = [
            {"g_mode": "ppg", "color_mode": "regiao", "filename": "grafo_simbiose_ppg_por_regiao"},
            {"g_mode": "ppg", "color_mode": "nota", "filename": "grafo_simbiose_ppg_por_nota"},
            {"g_mode": "regiao", "color_mode": "regiao", "filename": "grafo_simbiose_regiao"},
            {"g_mode": "nota", "color_mode": "nota", "filename": "grafo_simbiose_nota"}
        ]
        
        for config in export_configs:
            g_mode = config["g_mode"]
            color_mode = config["color_mode"]
            filename = config["filename"]
            
            print(f"\nProcessando {filename.upper()}...")
            data = calculate_metrics(db, group_by=g_mode, engine="tfidf", dataset="completo")
            
            if not data:
                print(f"Dados insuficientes para {g_mode}.")
                continue
                
            names = data["names"]
            sizes = data["sizes"]
            sim_matrix = data["matrix"]
            info = data["info"]
            n = len(names)

            # Para o modo PPG, usamos DiGraph (Grafo Direcionado) para refletir a assimetria do k-NN (k=3)
            # Para região/nota usamos DiGraph também para mostrar a força mútua das arestas ou Graph normal
            G = nx.DiGraph() if g_mode == "ppg" else nx.Graph()
            
            # Adicionar nós com metadados
            for i, name in enumerate(names):
                G.add_node(
                    name, 
                    size=sizes[i], 
                    regiao=info[name]["regiao"], 
                    nota=info[name]["nota"]
                )

            # Adicionar links baseados na lógica de Simbiose
            if g_mode == "ppg":
                # k-NN (k=3) - Mantém a direção da similaridade
                for i in range(n):
                    sims = []
                    for j in range(n):
                        if i != j:
                            sims.append((float(sim_matrix[i][j]), j))
                    sims.sort(key=lambda x: x[0], reverse=True)
                    for sim, j in sims[:3]:
                        # Aresta direcionada: names[i] -> names[j] (i tem j em seu top 3 de afinidade)
                        G.add_edge(names[i], names[j], weight=sim)
            else:
                # Conexões completas para Região e Nota (não-direcionadas, threshold 0.0)
                for i in range(n):
                    for j in range(i + 1, n):
                        sim = float(sim_matrix[i][j])
                        G.add_edge(names[i], names[j], weight=sim)

            # Desenho com Matplotlib
            plt.figure(figsize=(13, 11))
            
            # Ajuste do espaçamento dos nós (spring_layout)
            layout_k = 1.9 / np.sqrt(n) if g_mode == "ppg" else 1.0
            pos = nx.spring_layout(G, k=layout_k, iterations=70, seed=42)
            
            # Definir cores dos nós (efetiva e insensível a maiúsculas/minúsculas)
            node_color_list = []
            for node in G.nodes():
                if color_mode == "regiao":
                    node_reg = str(G.nodes[node]['regiao']).upper().strip()
                    node_color_list.append(region_colors.get(node_reg, '#d1d5db'))
                elif color_mode == "nota":
                    node_nota = str(G.nodes[node]['nota']).replace('Nota ', '').strip()
                    node_color_list.append(nota_colors.get(node_nota, '#d1d5db'))

            # Definir tamanho dos nós proporcional ao volume (ajustado para tamanho médio equilibrado)
            node_sizes = [np.log(G.nodes[node]['size'] + 1.1) * 260 + 80 for node in G.nodes()]

            # Desenhar nós
            nx.draw_networkx_nodes(
                G, pos, 
                node_size=node_sizes, 
                node_color=node_color_list, 
                edgecolors="#ffffff", 
                linewidths=1.2,
                alpha=0.95
            )

            # Desenhar arestas
            if g_mode == "ppg":
                # Grafo direcionado: desenha setas e aplica curvatura para evitar sobreposição em links de ida e volta
                for u, v, d in G.edges(data=True):
                    weight = d["weight"]
                    width = pow(weight, 3.5) * 4.0
                    alpha = float(np.clip(weight * 0.65, 0.15, 0.95))
                    nx.draw_networkx_edges(
                        G, pos,
                        edgelist=[(u, v)],
                        width=width,
                        edge_color="#4f46e5",
                        alpha=alpha,
                        arrowstyle='-|>',
                        arrowsize=10,
                        node_size=node_sizes, # Para recuar a seta até a borda do nó
                        connectionstyle='arc3,rad=0.15' # Curvatura para arestas bidirecionais
                    )
            else:
                # Grafo não direcionado normal para Região e Nota
                for u, v, d in G.edges(data=True):
                    weight = d["weight"]
                    width = pow(weight, 3.5) * 5.0
                    alpha = float(np.clip(weight * 0.7, 0.1, 0.95))
                    nx.draw_networkx_edges(
                        G, pos, 
                        edgelist=[(u, v)], 
                        width=width, 
                        edge_color="#4f46e5", 
                        alpha=alpha
                    )

            # Adicionar rótulos
            labels = {node: node for node in G.nodes()}
            
            # Desenha com fonte pequena (font_size=6.0) para encaixar perfeitamente os nomes compridos
            text_items = nx.draw_networkx_labels(
                G, pos, 
                labels=labels, 
                font_size=6.0, 
                font_weight="bold",
                font_color="#1f2937",
            )
            
            # Aplicar efeito de traçado branco ao redor do texto para contraste impecável (path_effects)
            import matplotlib.patheffects as path_effects
            for text_obj in text_items.values():
                text_obj.set_path_effects([
                    path_effects.Stroke(linewidth=1.8, foreground='white'),
                    path_effects.Normal()
                ])

            # Adicionar Legenda de Cores
            legend_elements = []
            if color_mode == "regiao":
                for reg, color in region_colors.items():
                    if reg != 'N/A':
                        legend_elements.append(
                            plt.Line2D([0], [0], marker='o', color='w', label=reg,
                                       markerfacecolor=color, markersize=10)
                        )
                plt.legend(handles=legend_elements, loc="upper right", title="Regiões Geográficas", fontsize=9, title_fontsize=10, framealpha=0.9)
            elif color_mode == "nota":
                for nota, color in nota_colors.items():
                    if nota != 'N/A':
                        legend_elements.append(
                            plt.Line2D([0], [0], marker='o', color='w', label=f"Nota {nota}",
                                       markerfacecolor=color, markersize=10)
                        )
                plt.legend(handles=legend_elements, loc="upper right", title="Notas CAPES", fontsize=9, title_fontsize=10, framealpha=0.9)

            # Estilo científico de Título
            title_text = {
                "ppg": f"Grafo de Simbiose Semântica entre PPGs (k-NN, k=3)\n(Nós coloridos por {'Região' if color_mode == 'regiao' else 'Nota CAPES'}, setas indicam direção da afinidade)",
                "regiao": "Grafo de Proximidade Semântica por Região Geográfica",
                "nota": "Grafo de Proximidade Semântica por Nota CAPES"
            }
            plt.title(title_text[g_mode], fontsize=12, fontweight="bold", pad=20, color="#111827")
            plt.axis("off")
            plt.tight_layout()

            # Salvar
            png_path = os.path.join(output_dir, f"{filename}.png")
            svg_path = os.path.join(output_dir, f"{filename}.svg")
            
            plt.savefig(png_path, dpi=300, bbox_inches='tight', facecolor='white')
            plt.savefig(svg_path, bbox_inches='tight', format='svg', facecolor='white')
            plt.close()
            
            print(f" -> Exportado com sucesso: {filename}.png / .svg")

    finally:
        db.close()

if __name__ == "__main__":
    generate_and_save_graphs()
