# WIP — Performance da Tela de Análises (`/analises`)

> Versão enxugada do diagnóstico de 2026-08-26 (histórico completo no git: `git log -- docs/BOTTLENECKS.md`).
> Banco: `academic_data.db` ~114 MB; vetores densos em `./chroma_db` (~575 MB).

## Problema original

A abertura de qualquer aba de Análises era lenta (TTFB 3-8 s + 2-5 MB de JSON + render WebGL) por quatro causas combinadas:

1. Backend síncrono sem cache (embeddings, `KMeans`, k-NN, PCA recalculados por request).
2. Computação duplicada (`summary` + `documents` de Topologia, `robustness` 3×).
3. Payloads sem filtro server-side (`thematic-data`, `topology/documents?limit=10000`).
4. Frontend em cascata + bundles pesados (`plotly.js-dist-min` ~3 MB carregado 2×).

## Já implementado (2026-08-27)

| Ação | Onde | Efeito medido |
|---|---|---|
| Cache server-side (`TTLCache` topology 64×14400 s, analytics 256×3600 s, header `X-Cache`, flag `ENABLE_CACHE`) | `backend/utils/cache.py`; decorators em `main.py`, `crud.py`, `topology/service.py` | `thematic-data` 2.16 s → 0.16 s (HIT); `topology/summary` 7.8 s → 0.37 s |
| `GZipMiddleware` (`minimum_size=1000`) | `main.py` | `ppg-types` 4904 → 941 B |
| `GET /analytics/topology/full` (pipeline 1× + helpers `*_from_data`); `Topologia.jsx` com 1 RTT | `main.py`, `topology/service.py` | −50% CPU a frio |
| Filtro server-side em `thematic-data` (`university`, `ppg`, `fields`, `skip`, `limit`) + `AbortController` | `main.py`, `Tematica.jsx`, `services/api.js` | payload −70% filtrado |
| `include_ipg=false` por padrão em `/publications/` e `/search/semantic`; `_IPG_CACHE` com TTL 1800 s + pre-warm no `lifespan` | `main.py`, `Dashboard.jsx` | Biblioteca sem IPG ~40-80 ms |
| `robustness` lazy: 1 critério por vez, cache LRU 8 e `AbortController` no painel | `TopologyRobustnessPanel.jsx` | abrir Robustez = 1 req |

Invalidação automática do cache em `POST /admin/embeddings/batch/collect` e `process-analytics`; manual em `POST /admin/cache/invalidate`.

## Pendências

- **Pré-agregação persistida** (`TopologyAnalysisRun`, `keyword_stats`, `motion_chart_cache`) e **`cluster_id` materializado** por `(engine, dataset, k)` — relevante se o corpus passar de ~10k pubs.
- **Code splitting**: `React.lazy` para `Tematica`/`plotly.js-dist-min` (dynamic import) e paginação/viewport culling em scatter3d.
- **React Query** + `debounce` + `AbortController` global em `services/api.js` (hoje só thematic/robustness).
- **Sampling LOD para 3D** quando `filteredData.length > 2000`.
- **Índices SQL**: `Publication(ppg_id, ano)`, `PPG(university_id)`.
- Decidir se `Biblioteca.jsx` deve exibir IPG (hoje não; se sim, passar `includeIpg: true`).
- Estruturais, só se necessário: Postgres + pgvector, worker pool/Celery para `KMeans`/`PCA`/k-NN, renderer mais leve que Plotly (`regl-scatterplot`/`deck.gl`).

## O que não fazer

- Aumentar `limit`/`k` sem cache (piora `O(n²)`).
- Mais `Promise.all` de endpoints pesados (contenção no SQLite e picos de RAM).
- Web Worker para `KMeans` sem filtrar/paginar antes.
