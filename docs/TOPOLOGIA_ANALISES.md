# Documentação Técnica: Módulo de Análises de Topologia

Este documento descreve a fundamentação teórico-metodológica, os algoritmos, a arquitetura de backend e as visualizações frontend do módulo de **Análises de Topologia** da plataforma *Scraping-Base-Academica*.

Ele registra o comportamento atualmente implementado em `backend/topology/` e `frontend/src/components/topology/`. O documento metodológico de referência (*Sugestões Alana 24 07.docx*) é uma fonte conceitual separada; esta página não implica que todos os seus preceitos tenham sido implementados.

---

## 1. Visão Geral e Fundamentação Metodológica

A análise de **Topologia Semântica** mapeia a produção acadêmica de teses e dissertações em um espaço vetorial contínuo $\mathbb{R}^D$, formado pelos vetores persistidos de embeddings de IA ou de TF-IDF. Para cada consulta, todos os vetores selecionados precisam ter a mesma dimensionalidade.

Nesse espaço vetorial, a distribuição das publicações, dos Programas de Pós-Graduação (PPGs), das Regiões Geográficas e das Notas CAPES é avaliada em três escalas complementares:

```
                            [ ESPAÇO VETORIAL D-DIMENSIONAL ]
                                           │
       ┌───────────────────────────────────┼───────────────────────────────────┐
       ▼                                   ▼                                   ▼
 [ 1. Escala Global ]             [ 2. Escala de Grupo ]              [ 3. Escala Local ]
  • Centroide Global               • Centroides por PPG                • IPL (Índice de Posição Local)
  • IPG (Índice de                 • Centroides por Região               • IPL_PPG, IPL_RG, IPL_NC
    Posição Global)                • Centroides por Nota CAPES         • Densidade Local e k-NN
  • Zonas (Top 20%, 60%, 20%)      • Coesão Interna do Grupo           • Integração e Homofilia
```

---

## 2. Escalas de Análise e Métricas Algorítmicas

### 2.1. Representação Vetorial ($X$)

Seja $\mathcal{P} = \{p_1, p_2, \dots, p_N\}$ o conjunto de $N$ publicações. Cada publicação é representada por um vetor $v_i \in \mathbb{R}^D$:
- **Engine IA (`engine=ai`)**: Vetores persistidos no campo `embeddings_ia`. A geração usa, por padrão, o modelo OpenAI configurado como `text-embedding-3-large`, mas o serviço de topologia não fixa nem valida o valor de $D$.
- **Engine TF-IDF (`engine=tfidf`)**: Vetores TF-IDF unigramas ou 2-grams (bi-gramas).
- **Datasets**:
  - `completo`: Título + Palavras-chave + Resumo.
  - `reduzido`: Título + Palavras-chave.
  - `pares`: Título + Palavras-chave com TF-IDF 2-grams.

---

### 2.2. Cálculo de Centroides ($c \in \mathbb{R}^D$)

Os centroides funcionam como polos de referência teóricos no espaço vetorial.

#### A. Centroide Global Observado ($c_{\text{obs}}$)
Média aritmética simples de todas as $N$ publicações do corpus, normalizada para norma $L_2$ unitária:
$$c_{\text{obs}} = \text{normalize}\left( \frac{1}{N} \sum_{i=1}^N v_i \right), \quad \text{onde } \text{normalize}(v) = \frac{v}{\|v\|_2}$$

#### B. Centroides de Grupo ($c_g$)
Para um dado agrupamento $G$ (PPG, Região ou Nota CAPES):
$$c_g = \text{normalize}\left( \frac{1}{|G|} \sum_{i \in G} v_i \right)$$

#### C. Centroide Global Balanceado ($c_{\text{bal}}$)
Média não ponderada dos centroides de cada grupo. Elimina o viés de volume de programas/regiões com super-representação documental:
$$c_{\text{bal}} = \text{normalize}\left( \frac{1}{K_{\text{grupos}}} \sum_{g=1}^{K_{\text{grupos}}} c_g \right)$$

#### D. Centroide Subamostrado via Monte Carlo / Bootstrap ($c_{\text{sub}}$)
Realiza $n_{\text{iterations}}$ (padrão: 20) iterações. Em cada iteração, sorteia sem reposição até $k_{\text{sample}}$ publicações por grupo ($k_{\text{sample}}=10$, ou o total do grupo quando menor), calcula o vetor médio dos elementos sorteados e obtém a média final das iterações. A interface denomina esta variação de Monte Carlo / Bootstrap, embora a amostragem de cada iteração seja sem reposição.

---

### 2.3. Indicadores de Centralidade e Zonas Globais

#### A. Similaridade de Cosseno com o Centroide Global (IPG / Centralidade Bruta)
$$\text{sim}(v_i, c) = \frac{v_i \cdot c}{\|v_i\|_2 \|c\|_2} \in [-1.0, 1.0]$$

#### B. Percentil de Centralidade ($\text{Percentil}_i$)
Mapeia a centralidade bruta para o intervalo $[0.0, 100.0]$ via ordenação por postos (*rank*):
$$\text{Percentil}_i = \frac{\text{rank}(\text{sim}_i) - 1}{N - 1} \times 100.0$$

#### C. Zonas de Posição Global
Conforme os quantis teóricos estabelecidos:
- **Núcleo Global (Top 20%)**: $\text{Percentil}_i \ge 80.0\%$
- **Zona Intermediária (60% Centrais)**: $20.0\% \le \text{Percentil}_i < 80.0\%$
- **Periferia Global (Bottom 20%)**: $\text{Percentil}_i < 20.0\%$

#### D. Índice de Posição Local (IPL)
Mede a similaridade da publicação $v_i$ em relação ao centroide do seu próprio subgrupo ($c_g$):
- $\text{IPL}_{\text{PPG}}$: Similaridade com o centroide do PPG da publicação.
- $\text{IPL}_{\text{RG}}$: Similaridade com o centroide da Região Geográfica.
- $\text{IPL}_{\text{NC}}$: Similaridade com o centroide do estrato CAPES.

---

### 2.4. Grafo de Vizinhança $k$-NN e Densidades Semânticas

Usando o algoritmo *Brute-Force Nearest Neighbors* com métrica de distância de cosseno $d_{\text{cos}}(u, v) = 1 - \text{sim}(u, v)$, constrói-se o grafo $k$-NN. Nas APIs e na interface, o padrão efetivo é $k=10$ (configurável de 1 a 50 na API e de 5 a 50 no controle visual); a função interna `build_knn_graph()` tem padrão próprio de $k=15$.

#### A. Densidade Local Global
Em corpus com ao menos dois documentos, calcula a média das similaridades de cosseno dos vizinhos mais próximos. A implementação usa $k_i = \min(k, N - 1)$, isto é, a quantidade de vizinhos efetivamente disponível após remover o próprio documento:
$$\text{Densidade Local}_i = \frac{1}{k_i} \sum_{j \in \text{kNN}(i)} (1 - d_{\text{cos}}(v_i, v_j))$$

#### B. Densidade Intragrupo ($k$-NN Interna)
Calcula a densidade semântica de $v_i$ considerando apenas os vizinhos mais próximos pertencentes ao **mesmo subgrupo** (mesmo PPG, mesma Região ou mesma Nota CAPES).

#### C. Densidade Intergrupo ($k$-NN Externa)
Calcula a similaridade média dos vizinhos do grafo $k$-NN de $v_i$ que pertencem a **outros subgrupos**:
$$\text{Densidade Intergrupo}_i = \frac{1}{|\{j \in \text{kNN}(i) : \text{grupo}(j) \neq \text{grupo}(i)\}|} \sum_{j \in \text{externos}} \text{sim}(v_i, v_j)$$

#### D. Coesão Interna do Grupo
Média das similaridades cruzadas par-a-par de todas as combinações de publicações do grupo $G$:
$$\text{Coesão}_G = \frac{1}{\binom{|G|}{2}} \sum_{i, j \in G, i < j} \text{sim}(v_i, v_j)$$

---

### 2.5. Integração Externa e Homofilia

Para cada documento $i$ com $k_i$ vizinhos disponíveis em $\text{kNN}(i)$:
- **Integração Externa**: Proporção de vizinhos $k$-NN que pertencem a grupos distintos do documento $i$:
   $$\text{Integração}_i = \frac{|\{j \in \text{kNN}(i) : \text{grupo}(j) \neq \text{grupo}(i)\}|}{k_i}$$
- **Homofilia**: Proporção de vizinhos $k$-NN do mesmo grupo, complementar à integração quando há vizinhos disponíveis:
  $$\text{Homofilia}_i = 1.0 - \text{Integração}_i$$

---

### 2.6. Tipologia dos 4 Quadrantes

A classificação tipológica cruza **Centralidade** (eixo X) e **Densidade** (eixo Y) com base nos limiares de corte (definidos por Média `mean` ou Mediana `median`):

| Quadrante | Rótulo Teórico | Centralidade | Densidade | Significado Conceitual |
| :--- | :--- | :---: | :---: | :--- |
| **Q1** | `nucleo_consolidado` | $\ge \text{Thresh}_C$ | $\ge \text{Thresh}_D$ | Temas centrais e fortemente adensados / consolidados. |
| **Q2** | `nucleo_heterogeneo` | $\ge \text{Thresh}_C$ | $< \text{Thresh}_D$ | Temas centrais com ampla diversidade / dispersão temática. |
| **Q3** | `especialidade_consolidada` | $< \text{Thresh}_C$ | $\ge \text{Thresh}_D$ | Nichos temáticos específicos e internamente coesos. |
| **Q4** | `periferia_dispersa` | $< \text{Thresh}_C$ | $< \text{Thresh}_D$ | Temas periféricos, emergentes ou isolados no campo. |

---

### 2.7. Diagnóstico de Robustez e Estabilidade de Ranqueamento

Para avaliar se o volume de publicações de um grupo distorce a estrutura do campo:
1. **Centroid Drift ($\Delta c$)**:
   $$\text{Drift} = 1.0 - \text{sim}(c_{\text{obs}}, c_{\text{bal}})$$
2. **Correlação de Postos de Spearman ($r_s$)**:
   Calcula as correlações Observado vs. Balanceado e Observado vs. Subamostrado (Monte Carlo). O índice de estabilidade abaixo é definido exclusivamente pela correlação Observado vs. Balanceado; a correlação subamostrada é informativa e também é retornada pela API.
3. **Índice de Estabilidade**:
   - **ALTA**: $r_s \ge 0.88$
   - **MODERADA**: $0.70 \le r_s < 0.88$
   - **BAIXA**: $r_s < 0.70$

---

## 3. Arquitetura do Backend (`backend/topology/`)

O backend é modularizado em 8 arquivos Python dentro de `backend/topology/`:

```
backend/topology/
├── __init__.py           # Documentação do pacote (não reexporta funções públicas)
├── centroids.py          # Cálculo de centroides global, grupo, balanceado e Monte Carlo
├── centrality.py         # Similaridade de cosseno, percentis e centralidade por grupo
├── density.py            # Densidade local k-NN, intragrupo, intergrupo e coesão interna
├── neighborhood.py       # Grafo k-NN (cosseno), índices de Integração e Homofilia
├── typology.py           # Classificação nos 4 Quadrantes (Q1 a Q4) e contagens
├── balancing.py          # Comparação observado vs balanceado vs subamostrado e Spearman
└── service.py            # Serviço orquestrador dos dados e agregação das APIs
```

### Endpoints da API FastAPI (`backend/main.py`)

| Endpoint | Método | Parâmetros | Descrição |
| :--- | :---: | :--- | :--- |
| `/analytics/topology/summary` | `GET` | `engine`, `dataset`, `k`, `threshold_method`, `university`, `ppg` | Estatísticas macro do campo, médias, desvio padrão, IQR e contagem por quadrante. |
| `/analytics/topology/documents` | `GET` | `engine`, `dataset`, `k`, `threshold_method`, `university`, `ppg`, `skip`, `limit` | Lista paginável de publicações enriquecidas com 3D PCA, IPL, densidades, homofilia e quadrante. |
| `/analytics/topology/groups` | `GET` | `group_by` (`ppg`\|`regiao`\|`nota`; também aceita `nota_capes`), `engine`, `dataset`, `k`, `threshold_method`, `university`, `ppg` | Agregação por subgrupo com participações globais (% Núcleo, % Periferia), densidades e centralidades do centroide de cada grupo contra as referências observada, balanceada e amostrada. |
| `/analytics/topology/robustness` | `GET` | `balance_by` (`ppg`\|`regiao`\|`nota`), `engine`, `dataset`, `k`, `threshold_method`, `university`, `ppg` | Diagnóstico de estabilidade e ordenação dos grupos por um critério específico. |
| `/analytics/topology/robustness/multicriteria` | `GET` | `engine`, `dataset`, `k`, `threshold_method`, `university`, `ppg` | Diagnóstico simultâneo de estabilidade para os 3 critérios (PPG, Região e CAPES). |

---

## 4. Estrutura e Painéis do Frontend (`frontend/src/components/topology/`)

O frontend é composto por 5 painéis React principais controlados pela aba pai `Topologia.jsx`. A página `Analises.jsx` fornece os seletores de engine e dataset; `TopologyControls.jsx` controla apenas $k$ e o método de limiar dos quadrantes:

```
frontend/src/components/topology/
├── TopologyFieldPanel.jsx       # Sub-aba "Visão do Campo"
├── TopologyPPGPanel.jsx         # Sub-aba "Análise por PPGs"
├── TopologyRegionPanel.jsx      # Sub-aba "Regiões Geográficas"
├── TopologyCapesPanel.jsx       # Sub-aba "Nota CAPES"
├── TopologyRobustnessPanel.jsx  # Sub-aba "Análise de Robustez"
└── TopologyControls.jsx        # Barra de parâmetros do módulo (k e limiar)
```

### Detalhamento das Telas:

1. **Visão do Campo (`TopologyFieldPanel.jsx`)**:
   - Cards de estatísticas macro (Total de Documentos, Centralidade Média, Densidade Média e Integração Global).
   - Visualizador de Projeção 3D PCA (*Plotly*) com coloração por Quadrante.
   - Gráficos de rosca da Distribuição por Quadrantes e Zonas de Posição Global.

2. **Análise por PPGs (`TopologyPPGPanel.jsx`)**:
   - **Seletor de Centroide**: *Observado*, *Balanceado*, *Monte Carlo (Subamostrado)*.
   - **Seletor de Densidade**: *Global*, *Intragrupo*, *Intergrupo (Outros PPGs)*.
   - **Gráfico 2D dos 4 Quadrantes**: Dispersão interativa dos PPGs com rótulos arrastáveis e callouts.
   - **Gráfico do PPG Selecionado**: Distribuição das publicações individuais ($IPL_{PPG}$ vs Densidade).
   - **Tabela Comparativa**: Lista de PPGs com colunas para *Centroide Observado/Balanceado/Amostrado*, *Densidade Intragrupo/Intergrupo*, *Núcleo Global (%)*, *Periferia Global (%)* e *Quadrante*.

3. **Regiões Geográficas (`TopologyRegionPanel.jsx`)**:
   - Análise agregada para as 5 Regiões (*Sul, Sudeste, Nordeste, Centro-Oeste, Norte*).
   - Destaque para **Homofilia Regional (%)** (% vizinhos da mesma região) vs **Integração Inter-regional (%)**.
   - Densidade Inter-regional e participação relativa no Núcleo/Periferia Global.

4. **Nota CAPES (`TopologyCapesPanel.jsx`)**:
   - Análise pelos estratos de avaliação da CAPES (*Notas 3, 4, 5, 6 e 7*), podendo também exibir o grupo `Sem Nota` quando houver registros sem nota.
   - Matriz de Desempenho e Coesão Cognitiva por nota.

5. **Análise de Robustez (`TopologyRobustnessPanel.jsx`)**:
   - Cards de métricas e tabelas comparativas de estabilidade e deslocamento de centroide (*Centroid Drift*).
   - Tabela de variação de ranqueamento de Spearman (*Observed Rank vs Balanced Rank vs Subsampled Rank*).
   - Card sintético com o Diagnóstico Multicritério.

---

## 5. Estrutura de Banco de Dados (`models.py`)

No schema do banco SQLite (`academic_data.db`), a infraestrutura de suporte à topologia inclui as seguintes tabelas principais em `backend/database/models.py`:

- **`topology_analysis_runs`**: Schema para registrar execuções de análise topológica (`engine`, `dataset`, `k_neighbors`, `balance_by`, `created_at`).
- **`publication_topology_cache`**: Schema para armazenar métricas por publicação (`centralidade_global`, `centralidade_percentil`, `densidade_local`, `integracao`, `homofilia`, `tipologia_quadrante`).

No estado atual, o serviço de topologia não cria registros nessas tabelas nem os consulta: as métricas são recalculadas a cada requisição.

---

## 6. Resumo das Fórmulas de Referência

| Indicador | Fórmula / Algoritmo | Unidade |
| :--- | :--- | :---: |
| **Similaridade de Cosseno** | $\text{sim}(u, v) = \frac{u \cdot v}{\|u\| \|v\|}$ | $[-1.0, 1.0]$ |
| **Percentil Global** | $\text{Percentil}_i = \frac{\text{rank}(\text{sim}_i) - 1}{N - 1} \times 100$ | $[0.0, 100.0]\%$ |
| **Densidade Local $k$-NN** | $\frac{1}{k_i} \sum_{j \in \text{kNN}(i)} \text{sim}(v_i, v_j)$, com $k_i=\min(k,N-1)$ | $[-1.0, 1.0]$ |
| **Integração Externa** | $\frac{\text{vizinhos de outros grupos}}{k_i}$, com $k_i$ igual ao número de vizinhos disponíveis | $[0.0, 1.0]$ |
| **Homofilia** | $1.0 - \text{Integração}$ | $[0.0, 1.0]$ |
| **Coesão Interna de Grupo** | $\frac{1}{\binom{\|G\|}{2}} \sum_{i < j \in G} \text{sim}(v_i, v_j)$ | $[-1.0, 1.0]$ |
| **Centroid Drift** | $1.0 - \text{sim}(c_{\text{obs}}, c_{\text{bal}})$ | $[0.0, 2.0]$ |
| **Correlação de Spearman ($r_s$)** | `scipy.stats.spearmanr` entre postos observados e balanceados (o rótulo de estabilidade usa esta comparação) | $[-1.0, 1.0]$ |

---

## 7. Divergências Mapeadas e Backlog de Código

Esta seção separa a documentação do comportamento atual das mudanças que poderiam ser realizadas no código. Os itens marcados como documentação já estão descritos nas seções anteriores e não exigem alteração de implementação.

| Divergência mapeada | Situação atual | Encaminhamento de código |
| :--- | :--- | :--- |
| Dimensão fixa de embeddings IA | O serviço consome vetores persistidos e não valida dimensionalidade. | **Melhoria recomendada:** validar que os vetores selecionados possuem forma consistente antes dos cálculos e retornar erro explicativo quando não possuírem. |
| Padrão de $k$ | APIs/UI usam 10; `build_knn_graph()` usa 15 como padrão interno. | **Melhoria de consistência:** alinhar o padrão interno a 10 ou tornar o argumento obrigatório; incluir testes para o valor efetivamente aplicado. |
| Densidade e integração em corpus pequeno | O código usa a quantidade de vizinhos disponíveis, o que corresponde à documentação atualizada. | **Correção recomendada:** tratar explicitamente corpus com menos de dois documentos, evitando cálculos sem vizinhos e respostas de API incompletas. |
| Estabilidade com subamostragem | O rótulo ALTA/MODERADA/BAIXA considera apenas Observado × Balanceado. | **Decisão metodológica pendente:** só alterar o algoritmo se a regra de estabilidade também precisar considerar a correlação subamostrada. |
| `__init__.py` sem reexportações | O pacote não define uma API pública por reexportação. | **Sem correção necessária.** Reexportar funções é uma melhoria arquitetural opcional, caso consumidores externos precisem dessa interface. |
| Parâmetros e aliases dos endpoints | As rotas aceitam mais parâmetros/aliases do que a tabela inicial documentava. | **Sem correção necessária.** A melhoria futura é validar estritamente `engine`, `dataset`, `group_by` e `balance_by`, em vez de aceitar valores não reconhecidos com fallback. |
| Centralidades de grupo versus vetores de centroide | A API retorna métricas escalares, não os vetores dos centroides. | **Sem correção necessária.** Expor os vetores seria uma extensão de API, caso alguma visualização ou integração realmente necessite deles. |
| Localização dos controles de engine/dataset | Esses controles pertencem a `Analises.jsx`, não a `TopologyControls.jsx`. | **Sem correção necessária.** Unificá-los no módulo seria somente uma mudança de experiência de uso. |
| Cor da projeção 3D e card de integração | A projeção 3D é agrupada por quadrante e o quarto card mostra integração global. | **Sem correção necessária.** Oferecer coloração por PPG ou um card de homofilia seria melhoria de visualização. |
| Robustez sem gráficos Plotly | O painel usa cards e tabelas comparativas. | **Melhoria de frontend opcional:** criar gráficos de Spearman e *drift* somente se forem requisitos de leitura visual. |
| Tabelas de execução e cache não utilizadas | O schema existe, mas o serviço recalcula os dados em cada requisição. | **Melhoria de backend pendente:** persistir `TopologyAnalysisRun` e `PublicationTopologyCache`, definir invalidação por parâmetros/dados de origem e reutilizar entradas válidas. |
