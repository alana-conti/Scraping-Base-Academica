# Testes E2E Funcionais (Playwright)

Cobertura de tela dos fluxos principais do frontend (`frontend/src/pages/*`).
Estratégia híbrida: maioria com API mockada + 1 smoke com backend real.

---

## Sumário

1. [Visão Geral](#visão-geral)
2. [Como Rodar](#como-rodar)
3. [Arquitetura](#arquitetura)
4. [Matriz de Fluxos](#matriz-de-fluxos)
5. [Padrões Obrigatórios](#padrões-obrigatórios)
6. [Regra de Manutenção](#regra-de-manutenção)
7. [Troubleshooting](#troubleshooting)

---

## Visão Geral

- Runner: `@playwright/test` (projeto `e2e` mockado + projeto `smoke` real).
- Config: `frontend/playwright.config.js` (`baseURL` localhost:5173, `webServer` sobe o Vite; smoke usa o backend de `VITE_API_URL`).
- Auth nos testes via `localStorage` (`token` + `user`) — ver `e2e/helpers/auth.js` (`loginAs`). O `AuthContext` lê isso no mount.
- Admin (`/admin`, `/acessos`) é **só UI mockada**: nenhum scraping, batch OpenAI ou job real é executado nos testes.
- `playwright-cli` (skill do repo) serve só para exploração manual; os testes automatizados usam o runner `@playwright/test`.

## Como Rodar

```bash
cd frontend
npm install
npx playwright install chromium

npm run test:e2e          # suite mockada (projeto e2e)
npm run test:e2e:ui       # modo interativo
npm run test:e2e:smoke   # backend real (exige uvicorn + DB seedado)
```

Via Make (raiz):

```bash
make test-e2e        # suite mockada
make test-e2e-smoke  # smoke backend real (sobe vite; backend esperado em :8001)
```

Variáveis úteis: `FRONTEND_PORT`, `BACKEND_PORT`, `VITE_API_URL`, `PLAYWRIGHT_BASE_URL`, `PLAYWRIGHT_NO_SERVER=1` (usa stack própria, ex: `make dev-d`).

## Arquitetura

```
frontend/
  playwright.config.js
  e2e/
    fixtures/   # um JSON por endpoint (stats, publications, citations-*, users, batches...)
    helpers/
      mocks.js  # mockApi(page, overrides) — page.route centralizado
      auth.js   # loginAs(page, ADMIN_USER | READER_USER)
    specs/
      auth.spec.js | dashboard.spec.js | analises.spec.js
      biblioteca.spec.js | vetorizacao.spec.js | referencias.spec.js
      acessos.spec.js | admin.spec.js
      smoke.real-backend.spec.js   # único SEM mock
```

`mockApi(page)` registra `page.route('**/...')` para todos os endpoints usados
(`/stats`, `/publications/`, `/search/semantic`, `/analytics/*`, `/api/citations/*`,
`/users*`, `/users/me/*`, `/admin/*`, `/token`, `/register`, ...).
Specs específicos sobrescrevem via `overrides` ou `page.route` adicional.

## Matriz de Fluxos

| Rota | Spec | Endpoints mockados | Asserções-chave |
|---|---|---|---|
| `/` | `dashboard.spec.js` | `stats`, `publications`, `semantic`, `universities` | stats 120, `pub-row`=2, paginação 1/3, `type=Tese`, `skip` página 2, `/search/semantic` |
| `/analises` | `analises.spec.js` | `tracking`, `ppg-types`, `universities` | filtros visíveis, aspecto Temática mostra engine/dataset, `ai`+`pares`→`completo` |
| `/biblioteca` | `biblioteca.spec.js` | `saved-publications`, `saved-analyses` | sem login→`/`, lista+remove, aba análises |
| `/vetorizacao` | `vetorizacao.spec.js` | `vectorization` | total 2, `vet-row`=2, dataset refetch, toggle IA |
| `/referencias` | `referencias.spec.js` | `citations/summary`, `citations/list` | total 42, `citation-row`=2, filtro autor refaz request |
| `/acessos` | `acessos.spec.js` | `users`, `popular-*` | não-admin negado, admin lista 2 + modal + `PUT /users/:id` |
| `/admin` | `admin.spec.js` | `batch/status`, `batch-jobs`, `pending-conflicts`, `authors` | negado p/ leitor, abas, `batch/start` mock, conflitos listam |
| smoke | `smoke.real-backend.spec.js` | nenhum | stats visível (30s) + navega `/referencias` |

## Padrões Obrigatórios

1. **Seletor**: `getByTestId` primeiro. Texto/classe Tailwind só como complemento. Novo elemento interativo/lista/contador exige `data-testid` (kebab-case, ex: `pub-row`, `search-input`, `tab-conflitos`).
2. **Um spec por rota** em `e2e/specs/<rota>.spec.js`. Fluxo novo = novo `test()` no spec da rota, não arquivo avulso.
3. **Mocks centralizados** em `helpers/mocks.js`. Não espalhar `page.route('**/stats')` pelos specs; usar `mockApi(page)` + `overrides`.
4. **Auth via `loginAs`** (nunca preencher login em specs de página logada, exceto `auth.spec.js`).
5. **Espera via `expect(...).toBeVisible()`** / `waitForRequest` / `waitForResponse`. Proibido `waitForTimeout`.
6. **Independência**: cada `test()` faz seu `goto` + mocks; sem estado compartilhado.
7. **Admin/jobs**: só UI mockada. Teste que dispare custo (OpenAI/scraping) é rejeitado em review.
8. **Canvas/WebGL** (`plotly`, `recharts`, `force-graph`): asserir container visível, nunca pixels.
9. **Trace/video** ficam retidos só em falha (`retain-on-failure`); anexar ao PR quando relevante.

## Regra de Manutenção

> Toda mudança em `frontend/src/pages/*` ou `frontend/src/components/*` que altere UI/fluxo **DEVE** criar ou atualizar o spec correspondente em `frontend/e2e/specs/` + `data-testid`. PR sem isso é incompleto (ver checklist do PR e `AGENTS.md ## Testing`).

Checklist ao alterar tela:

- [ ] Spec da rota criado/atualizado e passando (`npm run test:e2e`)
- [ ] `data-testid` adicionado para elementos novos/alterados
- [ ] Fixture atualizada se o contrato da API mudou
- [ ] Smoke continua verde (ou justificativa se backend mudou)

## Troubleshooting

- **Porta em uso**: `FRONTEND_PORT=5174 npm run test:e2e` ou `PLAYWRIGHT_NO_SERVER=1` contra `make dev-d`.
- **Total zerado / tabela vazia**: conferir `page.route` — axios usa `VITE_API_URL`; o pattern precisa ser `**/publications/?*` (barra final conta).
- **Flaky**: trocar espera fixa por `expect().toBeVisible()`; checar guarda anti-corrida do Dashboard (`requestIdRef`) — paginação rápida descarta resposta antiga.
- **Admin pede confirm**: `handleStartBatch` usa `window.confirm` (Playwright descarta o diálogo por padrão, o que cancela a ação). Registrar `page.on('dialog', (d) => d.accept())` antes do clique — ver `admin.spec.js`.
- **Browsers ausentes**: `npx playwright install chromium`.
