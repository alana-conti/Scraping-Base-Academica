# Diagnóstico de Performance — Tela de Análises (`/analises`)

> **Data:** 2026-08-26  
> **Escopo:** avaliação estática (sem alteração de código) da lentidão relatada ao abrir a tela de Análises em qualquer aba — `Temática`, `Topologia`, `Palavras-chave`, `Amostra`, `Dados por PPG`, `Referências`, `Tópico Específico`.  
> **Banco em disco:** `academic_data.db` ~804 MB (SQLite single-file).  
> **Arquivos-chave:** `frontend/src/pages/Analises.jsx`, `frontend/src/components/Tematica.jsx`, `frontend/src/components/Topologia.jsx`, `frontend/src/components/RoslingChart.jsx`, `frontend/src/components/MetricasLSA.jsx`, `frontend/src/components/PalavrasChave.jsx`, `frontend/src/components/DadosPPG.jsx`, `frontend/src/components/Amostra.jsx`, `frontend/src/components/CitationsAnalysis.jsx`, `backend/main.py`, `backend/topology/service.py`, `backend/database/crud.py`, `backend/database/models.py`, `frontend/src/services/api.js`.

---

## 1. Resumo executivo

A tela de Análises **não é lenta por um único motivo** — ela acumula quatro classes de gargalo que se reforçam:

1. **Backend síncrono sem cache** — toda abertura recomputa embeddings, `KMeans`, `k-NN`, `PCA` e similaridades em cima de `Text JSON` (`json.loads` por linha), bloqueando o worker do FastAPI.
2. **Computação duplicada por request** — `Topologia` e `Temática` pedem dois ou três endpoints que repetem o mesmo pipeline pesado (`summary` + `documents`, `robustness` 3×).
3. **Payloads gigantes sem filtro server-side** — `thematic-data` e `topology/documents?limit=10000` retornam o corpus inteiro (~5k pubs × 15-20 campos → 2-5 MB JSON) mesmo filtrando 1 PPG no cliente.
4. **Frontend em cascata + bundles pesados** — cada aba dispara 2-5 `useEffect` paralelos, `plotly.js-dist-min` (~3 MB) carregado 2×, `scatter3d`/`ForceGraph2D` e `html2canvas` no main thread, sem `React.lazy`, sem `AbortController`, sem `debounce`.

O efeito percebido é **TTFB de 3-8 s** (CPU) + **download/parse de 2-5 MB** + **render WebGL bloqueado**. A percepção de "sempre lento em qualquer tema" vem do fato de que mesmo o `GET /publications/` (Biblioteca) já dispara `topology/service.get_topology_data` via `get_ipg_map` (`backend/main.py:718`).

---

## 2. Como a tela está montada

`Analises.jsx:16` define o shell:

- Header `DashboardHeader` + `GlobalFilters` (`Analises.jsx:141`).
- Sidebar com 7 grupos (`Analises.jsx:164`).
- `renderContent()` (`Analises.jsx:105`) — `switch(selectedAspect)` monta **um componente por vez**.

Carga inicial (`Analises.jsx:38`):

```js
Promise.all([getAnalysisTrackingStats(), getUniversities(), getPpgTypesStats()])
```

| Aba | Componente | Endpoints disparados | Tipo de carga |
|---|---|---|---|
| Amostra | `Amostra.jsx:145` | `sample` + `tracking` + `stats-by-grade/region` | Full scan + `pd.read_excel` + N+1 queries |
| Dados por PPG | `DadosPPG.jsx:67` | `ppg-types` + `ppgs-years` + `ppg-missing` | 3 agregações `GROUP BY` + filtro client-side `useMemo:32` |
| Palavras-chave | `PalavrasChave.jsx:116` + `542` | `keywords?limit=0` + `keywords-evolution` + `keywords-by-ppg/year/grade/region` | Loops Python em todas as `palavras_chave` + `KeywordNormalizer` |
| **Temática** | `Tematica.jsx:26` (+ `RoslingChart:34` + `MetricasLSA:108`) | `thematic-data` + `clusters?k&engine&dataset` + `motion-chart` + `intra-cluster` + `inter-cluster` | **5 pipelines pesados** por abertura |
| **Topologia** | `Topologia.jsx:31` | `topology/summary` + `topology/documents?limit=10000` + `topology/groups` + `robustness/multicriteria` | `k-NN` + `PCA` + centróides (duplicado) |
| Referências | `CitationsAnalysis.jsx:102` | `citations/network` + `citations/analytics/summary` + `citations/list` | Joins `cited_references` + Louvain |
| Tópico Esp. | `TopicoEspecifico.jsx:133` | `publications?limit=50` + `custom-topic` | Paginado — menos crítico |

Todas reexecutam em `engine`/`dataset`/`filters`/`k`/`subTab` sem cache, sem cancelamento.

---

## 3. Gargalos detalhados

### 3.1 Backend síncrono, sem cache, sobre `Text JSON`

#### 3.1.1 `GET /analytics/thematic-data` — `backend/main.py:1363`

```python
model_cls = PublicationEmbedding if dataset=="completo" else PublicationEmbeddingReduzido
results = db.query(model_cls).options(joinedload(...)).all()  # tudo
for r in results:
    json.loads(r.coordenadas_tf_idf_2gram if dataset=="pares" else r.coordenadas_tf_idf)
    json.loads(r.coordenadas_embeddings_ia)
```

- **Sem `WHERE university/ppg`** no SQL — filtro é `Tematica.jsx:93` no cliente. Mesmo filtrando 1 PPG paga o corpus inteiro.
- **Payload** ~5k × `{id, titulo, universidade, programa, sigla, regiao, nota_capes, tipo, similaridade, x,y,z,x_ia,y_ia,z_ia}` → **2-5 MB JSON** não-comprimido. Parse no main thread do browser.
- Vetores/coords em `models.PublicationEmbedding:139` como `Text` (`JSON serializado`) → `json.loads` por linha, por request, sem `BLOB`/pgvector.

#### 3.1.2 `GET /analytics/clusters` — `backend/main.py:1432`

```python
vectors = [json.loads(r.vetorizacao_tf_idf / embeddings_ia) for r in results]  # 1536 dims se engine=ai
X = np.array(vectors)  # 5k × 1536 ≈ 30 MB RAM
KMeans(n_clusters=k, n_init="auto").fit_predict(X)  # O(n·k·d·iter) bloqueante
```

- Roda a cada `k`, `viewMode==='clusters'`, `filters`, `engine`, `dataset` (`Tematica.jsx:42`). Sem memoização. `sklearn` bloqueia o worker.

#### 3.1.3 `topology/service.get_topology_data` — `backend/topology/service.py:29` (pior offender)

Pipeline por request:

```python
X = np.array(vectors)
global_centroid = compute_global_centroid(X)
centralities = cosine_similarity_to_centroid(X, centroid)  # O(n·d)
knn_dist, knn_idx = build_knn_graph(X, k=10)               # O(n² log n)
densities = compute_local_density(knn_dist)
# + integrations/homophilies por PPG/Região/CAPES
# + intragroup/intergroup density + cohesion
# + compute_group_centroids + classify_quadrants
# + PCA(n_components=3).fit_transform(X)                    # O(n·d²)
# + loop por doc: IPLPPG/IPLRG/IPLNC + coords_3d anexados
```

- `Topologia.jsx:38` faz `Promise.all([getTopologySummary, getTopologyDocuments])` → **2× esse pipeline em paralelo** (cada endpoint chama `get_topology_data` de novo). `getTopologyGroups` idem.
- `GET /analytics/topology/documents` (`main.py:1899`) retorna `{"total": len(metadata), "data": metadata[skip:skip+limit]}` com `limit=10000` (`Topologia.jsx:40`) → **~5 MB JSON** com 20 métricas por doc.
- `GET /analytics/topology/robustness/multicriteria` (`service.py:644`) chama `get_topology_robustness` **3× sequencial** (PPG, Região, Nota) → **3× pipeline** num clique.

#### 3.1.4 `GET /api/analytics/motion-chart` — `backend/main.py:2035` / `crud.get_temporal_motion_data`

Série acumulada 2000-2026 por PPG (relevância, coesão, volume, idade). Full scan de embeddings + agregações Python cumulativas. Chamado sempre dentro de `Temática` (`RoslingChart.jsx:34`), mesmo sem o usuário ver o Rosling.

#### 3.1.5 `GET /analytics/metrics/intra-cluster` (`main.py:1509`) e `inter-cluster` (`main.py:1638`) — `MetricasLSA.jsx:105`

```python
# intra: para cada grupo
sim_matrix = cosine_similarity(X)  # pairwise O(m²) por grupo
cohesion = triu(sim_matrix,1).sum() / (m*(m-1)/2)
# inter: centróide por grupo + cosine entre centróides
centroids = [mean(X_grupo) for g in grupos]
sim_matrix = cosine_similarity(centroids)
```

- Dois endpoints chamados juntos, e ainda `Tematica` chama `RoslingChart`+`MetricasLSA` simultaneamente → **5 computações concorrentes** na mesma abertura.

#### 3.1.6 Efeito colateral global: `get_ipg_map` — `backend/main.py:718`

```python
_IPG_CACHE = {}
def get_ipg_map(db):
    topo_data = topology_service.get_topology_data(db, engine="ai", dataset="completo")
    _IPG_CACHE = {item["id"]: item["ipg"] for item in topo_data["metadata"]}
```

Chamado em **todo** `GET /publications/` (`main.py:772`) e `GET /search/semantic` (`main.py:894`), i.e., Biblioteca e Busca Semântica já pagam custo de topologia mesmo sem abrir Análises. Cache é `dict` em memória sem TTL/invalidação e é preenchido de forma síncrona no primeiro request.

#### 3.1.7 Outros endpoints com custo não-trivial

- `GET /analytics/keywords*` (`crud.py:578,624,732,783,841`) — iteram todas as `publications.palavras_chave`, `split(";")` + `KeywordNormalizer.normalize()` em Python puro, sem índice. `limit=0` em `PalavrasChave.jsx:116` pede **todas** as keywords para o `datalist`.
- `GET /analytics/sample` (`crud.py:902`) — `pd.read_excel("Informações PPGs.xlsx")` em disco a todo request + loop `for ppg in ppgs: count(teses)+count(dissertacoes)+incomplete_query.count()` → **N+1 queries** (~60).
- `GET /analytics/ppg-types/years/missing` (`crud.py:288,348,421`) — `JOIN PPG+University+Publication` + `GROUP BY` sem cache; `DadosPPG.jsx` ainda filtra client-side após buscar tudo.

### 3.2 I/O e banco

- **Vetores como `Text JSON`** (`models.py:139,154`) — custo de `json.loads/dumps` + sem índice vetorial.
- **SQLite single-file** — sem pool, writes bloqueiam reads, sem `pgvector`/`IVFFlat`, sem compressão.
- **Sem `GZipMiddleware`** — `CORSMiddleware` presente, mas JSON de 2-5 MB vai cru.
- **Sem índices dedicados** para `PublicationEmbedding(publication_id)`, `PPG(university_id)` além de FKs padrão.

### 3.3 Frontend — cascata, bundle e render

- **Waterfall sem `React.lazy`:** `Analises.jsx` monta `Tematica`/`Topologia`/etc. eager. Trocar `Temática → Topologia → Temática` refetch tudo (`useEffect` com `[dataset]`, `[subTab,k,thresholdMethod,filters,engine,dataset]`).
- **Filtro client-side:** `DadosPPG.jsx:32`, `PalavrasChave.jsx` (implicitamente), `Tematica.jsx:93`, `RoslingChart.jsx:75` — buscam corpus inteiro e filtram em `useMemo`.
- **Plotly duplo:** `Tematica.jsx:2` e `RoslingChart.jsx:2` fazem `import Plotly from 'plotly.js-dist-min'` (~3 MB min, ~1 MB gz). Bundle inicial mesmo se aba não visível. `scatter3d` com 5k pontos × N traces (1 trace por PPG, `Tematica.jsx:138`) → WebGL pesado, `hoverinfo: 'text'` com HTML por ponto.
- **ForceGraph2D** (`MetricasLSA.jsx:4`, `CitationsAnalysis.jsx:2`) com `d3Force('charge').strength(-900/-140)` + `html2canvas` para export → main thread bloqueado.
- **Sem `React Query`/`SWR`:** sem `staleTime`, deduplicação, retry ou cancelamento. Mudar `engine` rápido dispara requests corridos que competem.
- **Sem `debounce`:** `GlobalFilters` (`Analises.jsx:76`) atualiza `filters` síncrono → cada digitação/seleção dispara refetch topológico.
- **Sem virtualização/paginação visual:** listas e heatmaps (`MetricasLSA` heatmap 30×30, `PalavrasChave` Pareto) renderizam tudo.

---

## 4. Como confirmar (sem código)

1. **DevTools → Network:** filtrar `thematic-data`, `topology/*`, `clusters`, `motion-chart`. Observar `Waiting (TTFB)` vs `Content Download`. `TTFB > 1.5 s` = CPU backend; `Size > 2 MB` = payload.
2. **Backend timing:** envolver `get_topology_data`, `get_clusters`, `get_thematic_data` com `t0=time.perf_counter()` e `print(f"[timing] {name} {time.perf_counter()-t0:.2f}s")`.
3. **Lighthouse:** `Performance → Total Blocking Time` — checar `plotly.js-dist-min` e `ForceGraph2D`.
4. **DB sizing:** `SELECT count(*) FROM publication_embeddings; SELECT count(*) FROM publication_embeddings_reduzido; SELECT count(*) FROM publications;` para dimensionar `n` nas fórmulas `O(n²)`, `O(n·d)`.
5. **Reprodução isolada:** abrir `/analises` com `Preserve log` e alternar `engine=ai→tfidf` e `dataset=completo→reduzido→pares`, observar se `clusters` e `topology` recarregam.

---

## 5. Alternativas de otimização

### 5.1 Quick wins — horas, alto impacto (recomendado começar aqui)

| # | Ação | Onde | Efeito esperado |
|---|---|---|---|
| 1 | **Cache server-side** por `(engine,dataset,university,ppg,k,method,group_by)` com TTL (ex.: `cachetools.TTLCache` ou `functools.lru_cache` + invalidação em `admin/embeddings/batch/collect`) para `thematic-data`, `clusters`, `ppg-types/years/missing`, `keywords*`, `motion-chart`, `intra/inter`, `topology/*` | `main.py`, `crud.py`, `topology/service.py` | TTFB de 3-8 s → <300 ms em cache hit; `k`/`engine` instantâneo |
| 2 | **Dedup Topologia:** novo `GET /analytics/topology/full?engine=&dataset=&k=&method=&university=&ppg=` computa `get_topology_data` **1×** e retorna `{summary, documents, groups, thresholds}` | `main.py:1866-1981`, `Topologia.jsx:31` | Corta 50% CPU por aba (`summary`+`documents` hoje dobram) |
| 3 | **Filtro server-side em `thematic-data`:** `GET /analytics/thematic-data?engine=&dataset=&university=&ppg=&fields=x,y,z,ids` | `main.py:1363`, `Tematica.jsx:26` | Payload 5 MB → 200-600 KB filtrado; sem filtro client |
| 4 | **Tornar `get_ipg_map` opt-in:** `GET /publications?include_ipg=false` default; pré-aquecer `_IPG_CACHE` em startup async, não por request | `main.py:718,732,807` | Biblioteca abre sem pagar topologia |
| 5 | **Habilitar `GZipMiddleware`** | `main.py:73` | -60/-70% bytes wire |
| 6 | **Lazy `robustness`:** só computar ao entrar em `subTab==='robustez'` (já lazy) + computar 1 critério por vez com abas internas, não `multicriteria` 3× de uma vez | `Topologia.jsx:65`, `service.py:644` | Clique em Robustez não dispara 3 pipelines |

### 5.2 Médio prazo — dias

| # | Ação | Detalhe |
|---|---|---|
| 7 | **Pré-agregação persistida** | `TopologyAnalysisRun`/`PublicationTopologyCache` (`models.py:376,392`) + tabelas `keyword_stats`, `motion_chart_cache`. Job noturno via `admin_tasks.calculate_ai_analytics` (`main.py:2026`) popula. Endpoints só leem. |
| 8 | **Cluster assignment materializado** | Coluna `cluster_id` por `(engine,dataset,k)` pré-computada, não `KMeans` on-the-fly. |
| 9 | **Code splitting + paginação visual** | `React.lazy(() => import('./Tematica'))`, `import('plotly.js-dist-min')` dinâmico; `thematic-data?skip/limit` ou `viewport culling` (render só pontos no frustum). |
| 10 | **Vetores em `BLOB`/pgvector** | `msgpack`/`npy` em `BLOB` ou migração para `pgvector` + `IVFFlat` index; elimina `json.loads` por linha. |
| 11 | **Debounce + Abort + React Query** | `filters` com `debounce 400 ms` + `AbortController` em `services/api.js:1`; `useQuery({staleTime: 5*60_000, gcTime: 30*60_000})`. |
| 12 | **Sampling LOD para 3D** | Se `filteredData.length > 2000`, enviar amostra estratificada; restante em Web Worker; `marker.size` e `hoverinfo` simplificados. |

### 5.3 Estrutural — semanas (se o corpus crescer)

| # | Ação | Motivo |
|---|---|---|
| 13 | **Migrar SQLite → Postgres + pgvector** | Concorrência, índices vetoriais, agregações SQL, `COPY` para ingestão. |
| 14 | **Worker pool / Celery / BackgroundTasks** | Mover `KMeans`, `PCA`, `k-NN` para job assíncrono + polling (`BatchJob` já existe para embeddings/citações). |
| 15 | **Trocar `plotly.js-dist-min` por renderer mais leve** | `plotly.js-basic-dist` ou `deck.gl`/`regl-scatterplot` para scatter3d de 5k+ pontos. |
| 16 | **Indices e materialized views** | `CREATE INDEX` em `Publication(ppg_id, ano)`, `PublicationEmbedding(publication_id)`, `PPG(university_id)`; views para `ppg-types/years`. |

### 5.4 O que **não** fazer agora

- Aumentar `limit` ou `k` sem cache — piora `O(n²)`.
- Adicionar mais `Promise.all` paralelos de endpoints pesados — aumenta contenção SQLite e picos de RAM (30 MB por `KMeans` × N workers).
- Client-side `Web Worker` para `KMeans` sem antes filtrar/paginar — ainda transfere 30 MB de vetores para o worker.

---

## 6. Estimativa de ganho

| Cenário | TTFB Temática | TTFB Topologia | Payload wire (gz) | Troca `k`/`engine` |
|---|---|---|---|---|
| Hoje (sem cache, duplicado) | 3-8 s | 4-10 s (robustez 3×) | 2-5 MB cru → 1-2 MB gz (sem gzip) | 3-5 s |
| Após 1+2+3+5 (cache + dedup + filtro server + gzip) | 0.2-0.4 s (hit) / 2-3 s (miss) | 0.3-0.5 s (hit) | 0.3-0.6 MB gz | <200 ms (hit) |
| Após 7+8+11 (pré-agregado + React Query) | <200 ms | <200 ms | <300 KB | instantâneo |

---

## 7. Próximos passos sugeridos

1. **Medir** (seção 4) e confirmar `n` e TTFB por endpoint.
2. **Implementar 1+2+5** primeiro — menor risco, maior alívio.
3. Em seguida **3+4+6** para cortar payload e I/O espúrio.
4. Avaliar **7+8** se o volume passar de 5k para 10-20k pubs.

---

## 8. Referências no código

- `frontend/src/pages/Analises.jsx:38-63` — `fetchInitialData`.
- `frontend/src/components/Tematica.jsx:26-57` — `getThematicData` + `getClusters` + `RoslingChart` + `MetricasLSA` aninhados.
- `frontend/src/components/Topologia.jsx:31-78` — `fetchData` com `summary`+`documents` duplicados, `robustness/multicriteria`.
- `frontend/src/components/RoslingChart.jsx:34` — `getMotionChartData`.
- `frontend/src/components/MetricasLSA.jsx:108-128` — `getIntraClusterMetrics` + `getInterClusterMetrics`.
- `backend/main.py:718-729` — `_IPG_CACHE` + `get_ipg_map`.
- `backend/main.py:1363-1430` — `thematic-data`.
- `backend/main.py:1432-1506` — `clusters` + `KMeans`.
- `backend/main.py:1509-1812` — `intra/inter-cluster`.
- `backend/main.py:1866-1981` — `topology/*`.
- `backend/topology/service.py:29-257` — `get_topology_data` (pipeline completo).
- `backend/database/crud.py:288-490` — `ppg-types/years/missing`, `ppg-stats`, `keywords*`.
- `backend/database/crud.py:902-1194` — `get_analytics_sample` (`pd.read_excel` + N+1).
- `backend/database/models.py:122-192` — `PublicationEmbedding` com `Text JSON`.
- `frontend/src/services/api.js:1-523` — `axios` sem `AbortController`/`staleTime`.

---

## 9. Atualização — Verificação pós-alterações recentes (2026-08-26, após `e87a1fa`)

**Método:** `git log --oneline --since="48h"`, `git diff e87a1fa..HEAD --stat`, `git diff HEAD -- <arquivos de gargalo>` e leitura direta de `Analises.jsx`, `Tematica.jsx`, `Topologia.jsx`, `MetricasLSA.jsx`, `RoslingChart.jsx`, `PalavrasChave.jsx`, `DadosPPG.jsx`, `topology/service.py`, `main.py`, `crud.py`, `models.py`, `services/api.js`.

**Resultado: nenhum item de gargalo apontado nas seções 3 e 5 foi alterado.** As mudanças das últimas horas foram **isoladas à integração OpenAlex** (deduplicação de autores canônicos + evidência/expansão OpenAlex para citações).

**Commits desde `e87a1fa` (BOTTLENECKS):**
- `dd3db17` — `Atualizado schema do banco para suportar integração com OpenAlex` (apenas `backend/main.py:_ensure_openalex_schema` + `OPENALEX_API_KEY`, `openalex_client/service`, `AdminControl.jsx`, `services/api.js` para evidências em lote).

**Diff `e87a1fa..HEAD` (9 arquivos, +317/-36):**
- `backend/main.py` — apenas `get_openalex_evidence`/`batch_openalex_evidence`/`get_openalex_expansion` agora propagam `429 Retry-After` e validam `OPENALEX_API_KEY` (`main.py:132-137`). Nenhuma alteração em `thematic-data:1363`, `clusters:1432`, `intra/inter-cluster:1509/1638`, `topology/*:1866`, `get_ipg_map:718`, `GZipMiddleware`, ou cache.
- `backend/utils/openalex_client.py` / `openalex_service.py` — novo cliente/camada de cache TTL 30d **exclusivo para OpenAlex** (`OpenAlexWorkCache`/`OpenAlexAuthorCache` em `models.py:414-454`). Não afeta `PublicationEmbedding` vetorial.
- `frontend/src/services/api.js` — adiciona `getOpenAlexEvidence`/`batchOpenAlexEvidence`/`getOpenAlexExpansion` e tratamento `429`. Nenhum `AbortController`, `React Query` ou `cache` para `thematic-data`/`topology`/`clusters`/`motion-chart`.
- `frontend/src/pages/AdminControl.jsx` / `NavBar.jsx` / `Acessos.jsx` — UI de pilot/batch OpenAlex, sem relação com `/analises`.
- **Arquivos de gargalo com diff vazio** (`git diff HEAD --`): `Analises.jsx`, `Tematica.jsx`, `Topologia.jsx`, `MetricasLSA.jsx`, `RoslingChart.jsx`, `PalavrasChave.jsx`, `DadosPPG.jsx`, `topology/service.py`, `crud.py`, `models.py` (trecho vetorial). Confirmado `workdir == HEAD`.

**Checagem item-a-item (seção 3):**

| Item BOTTLENECKS | Status pós-mudanças | Evidência |
|---|---|---|
| 3.1.1 `thematic-data` sem `WHERE` + payload 2-5 MB | **Inalterado** | `main.py:1363` idêntico a `e87a1fa`; `Tematica.jsx:26` ainda `getThematicData(dataset)` sem filtro server-side |
| 3.1.2 `clusters` KMeans on-the-fly | **Inalterado** | `main.py:1432` sem cache; `Tematica.jsx:42` sem memo |
| 3.1.3 `topology/service.get_topology_data` duplicado (`summary`+`documents` 2×, `multicriteria` 3×) | **Inalterado** | `service.py:29-257` diff vazio desde `298cd48`; `Topologia.jsx:31-40` ainda `Promise.all([summary, documents])` com `limit=10000` |
| 3.1.4 `motion-chart` full scan | **Inalterado** | `main.py:2035`/`crud.get_temporal_motion_data` sem cache |
| 3.1.5 `intra/inter-cluster` pairwise `O(m²)` | **Inalterado** | `main.py:1509/1638` sem cache; `MetricasLSA.jsx:108` igual |
| 3.1.6 `get_ipg_map` em todo `/publications/` | **Inalterado** | `main.py:718-729` ainda `topology_service.get_topology_data(..., engine="ai", dataset="completo")` síncrono por request; `_IPG_CACHE` sem TTL |
| 3.1.7 `keywords*` loops + `sample` N+1 + `ppg-types` GROUP BY | **Inalterado** | `crud.py:578/902` sem cache/paginação |
| 3.2 `Text JSON` + SQLite + sem `GZipMiddleware` | **Inalterado** | `models.py:139/154` ainda `Text`; `main.py:73` só `CORSMiddleware`; `academic_data.db` 804 MB |
| 3.3 Frontend waterfall + Plotly duplo + sem `React.lazy`/`Abort`/`debounce` | **Inalterado** | `Analises.jsx:38`/`Tematica.jsx:2`/`RoslingChart.jsx:2` imports idênticos; `services/api.js` sem `AbortController` |

**O que *melhorou* (fora de `/analises`):**
- `CitationsAnalysis` / curadoria de conflitos agora tem cache OpenAlex (`openalex_work/author_cache` TTL 30d) e batch `429`-aware (`batchOpenAlexEvidence` evita N+1 até 50 refs/página). Isso **não** mitiga nenhum gargalo de Temática/Topologia, mas reduz chamadas OpenAlex repetidas em `pending-conflicts`.

**Conclusão:** O diagnóstico e as 16 alternativas das seções 5.1-5.4 permanecem **100% válidas**. Nenhum quick win (cache server-side, dedup `topology/full`, filtro server-side em `thematic-data`, `include_ipg` opt-in, `GZipMiddleware`, lazy `robustness`) foi implementado nas últimas horas. Recomendação mantém-se: iniciar por **1+2+5** (cache + dedup + gzip) — menor risco, maior alívio para `/analises`.

> Nota sobre linhas: `main.py:718→~725` e `topology/*:1866→~1875` deslocaram +5-10 linhas pelos imports `OPENALEX_API_KEY`/`JSONResponse`, mas o código de gargalo é byte-a-byte idêntico.
