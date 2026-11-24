# AGENTS.md — Scraping-Base-Academica

## Project Overview

Academic scraping, NLP processing, and visualization platform for Brazilian postgraduate
theses and dissertations. Collects metadata from 28+ institutional repositories, stores
them in SQLite via SQLAlchemy, and applies TF-IDF / OpenAI embeddings for semantic search,
3D visualization, and clustering.

---

## Build / Run / Test Commands

### Backend (Python 3.12+ / FastAPI)

```bash
# Activate (Windows PowerShell):
.venv\Scripts\Activate.ps1

# OR
# Activate (Mac OS / WSL):
source .venv/bin/activate

# Run the API server (from project root) — Docker maps 8001:8001, manual can use 8001
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8001

# Run a single test
python -m pytest backend/tests/utils/test_citation_parser.py -v
# Or run the test directly:
python backend/tests/utils/test_citation_parser.py

# Run all tests
python -m pytest backend/tests/ -v
```

### Frontend (React 18 / Vite / Tailwind CSS)

```bash
cd frontend
npm install
npm run dev        # Start dev server (http://localhost:5173)
npm run build      # Production build
npm run lint       # ESLint (js, jsx — max-warnings 0)
npm run preview    # Preview production build
npm run test:e2e       # Playwright E2E (API mockada, projeto `e2e`)
npm run test:e2e:ui    # Playwright em modo interativo
npm run test:e2e:smoke # Smoke com backend real (projeto `smoke`, exige uvicorn + DB seedado)
```

### Makefile — Docker dev / build / prod (preferred over raw compose)

`Makefile` wraps the single `docker-compose.yml` (parametrized via `VITE_API_URL`, `VITE_FRONTEND_URL`, `BACKEND_PORT`, `FRONTEND_PORT`; defaults = dev `http://localhost:8001`/`http://localhost:5173`). Production bake: `https://academic-base.guivi.tech` (front) + `https://api.academic-base.guivi.tech` (back), images `guideschamps/scraper-backend:latest` / `guideschamps/scraper-frontend:latest`.

```bash
make help              # list all targets + resolved env
make dev               # dev foreground: VITE_API_URL=http://localhost:8001 ... docker compose up --build
make dev-d             # dev detached (-d) + ps  (aliases: dev-detached, up)
make build             # prod bake: VITE_API_URL=https://api.academic-base.guivi.tech ... build (com cache) + push (needs docker login; FRESH=1 p/ rebuild total)
make prod              # prod deploy: pull + up -d with PROD_ENV (no rebuild) — use on server
make config-dev        # compose config resolved as dev
make config-prod       # compose config resolved as prod
make logs / ps / health / down / clean / prod-restart
```

Key targets: `dev` = build local dev; `build` = bake prod + push; `prod` = pull + `up -d` prod. Overrides: `TAG=v1.2 make build`, `BACKEND_PORT=8001 FRONTEND_PORT=5173 make dev`, `REGISTRY=...`. Manual equivalent without make: `VITE_API_URL=... docker compose up --build` / `BUILDKIT_INLINE_CACHE=1 VITE_API_URL=... docker compose build && docker push` + `docker compose pull && docker compose up -d`.

### Database

- SQLite file: `academic_data.db` (project root, ~114 MB)
- Dense vectors live in `./chroma_db` (ChromaDB, ~575 MB) — not in SQLite
- Tables auto-created on backend startup via `models.Base.metadata.create_all()`
- Managed with Git LFS — **dev only**. Production also runs SQLite, but on its **own** `academic_data.db` on the server (real users and logs, bind-mounted into the container). It diverges from the LFS copy: a committed `.db` would either block the deploy's `git pull` or overwrite production data. Never commit it unless explicitly asked.

#### Alembic (schema changes — mandatory workflow)

- Every database schema change **must** be a new Alembic revision in `backend/alembic/versions/`. No ad-hoc `ALTER TABLE`, no new `migrate_*.py` scripts, no logic in import-time helpers.
- Every revision **must** have a working `downgrade()`. Validate the round-trip during development and again before deploy:
  `make db-scratch` (or `DATABASE_URL="sqlite:///./academic_data.scratch.db"`, never the real ~114 MB file) → `upgrade head` → `downgrade base` → `upgrade head` → `current` shows head.
- Before deploy: `make migrate-check` must pass (single head, DB stamped) and `make migrate-diff` must report no *new* drift beyond the known ones documented in the baseline revision. Commit `models.py` and the revision file; the resulting `academic_data.db` is committed **only if the user explicitly asks** (see `## Commits` — no LFS commits by default). Production never receives schema via LFS: it gets it from the automatic `upgrade` below.
- **Production runs `alembic upgrade head` automatically** when the backend container starts (`command` in `docker-compose.yml`). If it fails, the container does not come up and the CD health check fails. Therefore every revision must be idempotent (inspector guards, as in existing revisions) and safe to run against a live database with real data; never put destructive data changes in a revision without asking. The same command also runs in `make dev`. `_ensure_openalex_schema` in `main.py` is FROZEN (do not extend).
- Prefer the Makefile wrappers: `make migrate` (upgrade local), `make migrate-new MSG="..."` (new autogenerate revision), `make migrate-check`, `make migrate-diff`, `make db-scratch`. If `make` is unavailable, use the Alembic CLI directly from the project root: `.venv/bin/alembic -c backend/alembic.ini <upgrade|downgrade|current|heads|check|revision>`. Config: `backend/alembic.ini`, `backend/alembic/env.py` (`render_batch=True` for SQLite).

---

## Architecture

```
/                         Project root
├── backend/              Python FastAPI API
│   ├── main.py           Routes, FastAPI app, scraper registry
│   ├── auth.py           JWT auth, bcrypt password hashing
│   ├── database/
│   │   ├── models.py     SQLAlchemy ORM models (11 tables)
│   │   ├── crud.py       All DB query operations
│   │   ├── connection.py Engine, SessionLocal, get_db()
│   │   └── dtos.py       Pydantic response DTOs
│   ├── scrapers/
│   │   ├── base.py       BaseScraper ABC — every scraper inherits this
│   │   ├── furb.py       Example: FURB scraper (Selenium + BeautifulSoup)
│   │   └── ...           28 institution-specific scrapers
│   ├── utils/
│   │   ├── ai_handler.py     OpenAI embeddings client
│   │   ├── nlp_processor.py  spaCy NLP pipeline (tokenize, lemmatize)
│   │   ├── keyword_normalizer.py  Keyword dedup/normalization
│   │   ├── citation_parser.py     Reference extraction from PDFs
│   │   └── admin_tasks.py        Async batch tasks
│   ├── scripts/          Batch processing scripts (embeddings, NLP, 3D coords)
│   ├── tests/            Test files (mirrors source structure)
│   │   ├── utils/        Tests for backend/utils/ modules
│   │   └── scrapers/     Tests for backend/scrapers/ modules
│   └── requirements.txt  Python dependencies
├── frontend/             React SPA
│   ├── Dockerfile        Multi-stage Node 20 -> Nginx 1.27 (Vite bake via VITE_API_URL)
│   ├── nginx.conf        SPA fallback + gzip + cache
│   └── src/
│       ├── App.jsx       Router (6 routes)
│       ├── pages/        Dashboard, Analises, Biblioteca, Vetorizacao, Acessos, AdminControl
│       ├── components/   Reusable UI (NavBar, Table, Charts, Modals, etc.)
│       ├── contexts/     AuthContext (JWT login state)
│       └── services/     Axios API wrapper (VITE_API_URL)
├── docker-compose.yml    Parametrized (VITE_API_URL, VITE_FRONTEND_URL, BACKEND_PORT, FRONTEND_PORT)
├── Makefile              dev / build (prod bake+push) / prod (pull deploy) — see Makefile section
├── .agents/skills/       Project agent skills (e.g. playwright-cli)
├── .dockerignore         Optimizes backend build context (ignores DB + chroma_db)
└── academic_data.db      SQLite database (LFS tracked, bind mount in compose)
```

---

## Agent Skills

- Project skills live in `.agents/skills/` (project-scoped, committed to repo). Verify with `npx skills list`.
- Currently installed: `playwright-cli` (`.agents/skills/playwright-cli/SKILL.md`) — browser automation via the `playwright-cli` command (`open`, `goto`, `snapshot`, `click`, `fill`, `eval`, `screenshot`, `close`, etc.).
- Use `playwright-cli` for E2E / UI verification against `http://localhost:5173` (frontend) and `http://localhost:8001` (backend). Always `close` / `close-all` after use.
- `start-task` + `close-task` (`.agents/skills/start-task/SKILL.md`, `.agents/skills/close-task/SKILL.md`) — optional parallel work in git worktrees (`/start-task`, `/close-task`). See `## Worktrees (opcional)`.

---

## Worktrees (opcional)

- Parallel isolated work is possible via `/start-task <tarefa>` (creates local branch + worktree in `.worktrees/<slug>` from the active branch) and `/close-task <slug> [--base <branch>]` (merges into `main` by default, removes worktree and branch).
- Worktrees live in `.worktrees/` (git-ignored). `.venv` and `frontend/node_modules` are shared via symlink — never recreate per worktree. `.env` is copied (not linked). DB (`academic_data.db`, ~114 MB, LFS; vetores densos em `./chroma_db`, ~575 MB) is not copied by default (`--db=copy|scratch` when needed).
- One Docker stack at a time (`container_name` is fixed); extra worktrees run in manual mode (uvicorn + vite) with shifted ports (+10 per task).

---

## Environment Variables

Required in `.env` (copy from `.env.example`):

```ini
DATABASE_URL=sqlite:///./academic_data.db
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=text-embedding-3-large
SECRET_KEY=your_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480
```

---

## Code Style — Python (Backend)

### General

- Python 3.12+ (uses `dict[str, type]` type hints, `list[int]` lowercase generics)
- No linter/formatter is enforced; follow existing patterns in the codebase
- Indentation: 4 spaces
- Line length: no strict limit observed; keep lines reasonable (~120 chars)

### Imports

- Standard library first, then third-party, then local — but not always PEP 8 sorted
- Use explicit imports: `from .database import models, connection, crud, dtos`
- Relative imports within backend package: `from .scrapers.base import BaseScraper`
- `load_dotenv()` called near top of files that use env vars
- Heavy use of inline imports inside functions (especially sklearn, numpy, json in crud.py)

### Naming Conventions

- **Classes**: PascalCase — `BaseScraper`, `FurbScraper`, `AIHandler`, `NLPProcessor`, `PublicationDTO`
- **Functions/methods**: snake_case — `get_or_create_university`, `run_scraper_task`
- **Variables**: snake_case — `existing_data`, `pub_data`, `filtered_item`
- **Constants**: UPPER_SNAKE_CASE — `DEFAULT_DOWNLOAD_DIR`, `SECRET_KEY`, `ALGORITHM`
- **DB models/tables**: singular table names in snake_case — `publications`, `universities`, `ppgs`
- **Columns**: snake_case Portuguese — `nome_programa`, `tipo_documento`, `palavras_chave`
- **Pydantic models**: PascalCase — `UserCreate`, `ScrapeRequest`, `PublicationDTO`

### Type Hints

- Use `typing` module: `Optional`, `List`, `Dict`, `Any`
- Return types rarely annotated on route handlers (FastAPI infers)
- `Session` typed as `sqlalchemy.orm.Session`
- Scraper `run()` returns `List[Dict[str, Any]]`

### Error Handling

- FastAPI routes raise `HTTPException` with appropriate status codes
- `try/except` with `db.rollback()` in database operations
- Scraper tasks wrapped in `try/except` with `print()` logging
- `IntegrityError` caught for duplicate detection
- No formal logging framework — uses `print()` statements throughout

### Database Patterns

- SQLAlchemy ORM with `declarative_base()`
- Dependency injection via `Depends(get_db)` yielding `Session`
- `get_or_create_*` helper pattern for idempotent inserts
- Title-based deduplication: `crud.create_publication()` checks existing by `titulo`
- Relationships: `University` 1:N `PPG` 1:N `Publication` 1:1 `PublicationEmbedding`
- JSON-serialized vectors stored in `Text` columns (parsed with `json.loads()`)

### Scraper Pattern

- All scrapers inherit `BaseScraper` (ABC) and implement `run(existing_urls=None)`
- Set `self.university_name`, `self.ppg_name`, `self.region` in `__init__`
- Use `self.download_dir` for PDF downloads (configurable via `DOWNLOAD_DIR` env var)
- Return list of dicts matching `Publication` model column names
- Scrapers registered in `SCRAPERS` dict in `main.py` (currently all commented out)

### Pydantic / DTOs

- Use `ConfigDict(from_attributes=True)` for ORM mode (Pydantic v2 style)
- DTOs in `backend/database/dtos.py` — used for API response serialization
- Request models defined inline in `main.py` (e.g., `UserCreate`, `ScrapeRequest`)

---

## Testing

### Stack

- **Framework**: `unittest` (stdlib) — all tests use `unittest.TestCase`
- **Runner**: `pytest` or `python <file>.py` directly (both work)
- **DB**: in-memory SQLite via `create_engine("sqlite:///:memory:")` — no side effects on `academic_data.db`

### Directory structure

Tests mirror the source directory. Each test file covers one module:

```
backend/tests/
├── utils/
│   └── test_citation_parser.py   ← tests for backend/utils/citation_parser.py
└── scrapers/
    └── test_uems_scraper.py      ← tests for backend/scrapers/uems.py
```

**Rule**: when creating tests for `backend/<subdir>/<module>.py`, create `backend/tests/<subdir>/test_<module>.py`.

### Naming conventions

| Element | Convention | Example |
|---------|-----------|---------|
| File | `test_<module>.py` | `test_citation_parser.py` |
| Class | `Test<FunctionOrConcept>` | `TestResolveAuthorEntity`, `TestFindSimilarCitedReference` |
| Method | `test_<what_it_tests>` | `test_exact_canonical_match`, `test_title_year_mismatch` |

### Pattern

Each test class follows this structure:

```python
class TestSomething(unittest.TestCase):
    def setUp(self):
        # Create in-memory DB + tables
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        # Seed test data...

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_<case>(self):
        # Arrange → Act → Assert
```

### Running tests

```bash
# Run all tests in a file
python -m pytest backend/tests/utils/test_citation_parser.py -v

# Run a single test class
python -m pytest backend/tests/utils/test_citation_parser.py::TestResolveAuthorEntity -v

# Run directly (no pytest needed)
python backend/tests/utils/test_citation_parser.py
```

### Frontend E2E (Playwright — obrigatório ao alterar telas)

- **Stack**: `@playwright/test` (`frontend/playwright.config.js`, projetos `e2e` mockado + `smoke` real). Detalhes e padrões em `docs/dev/E2E_TESTS.md`.
- **Rule**: toda mudança em `frontend/src/pages/*` ou `frontend/src/components/*` que altere UI/fluxo **DEVE** criar ou atualizar o spec correspondente em `frontend/e2e/specs/` + `data-testid`. PR sem isso é incompleto (ver `.github/PULL_REQUEST_TEMPLATE.md`).
- Admin (`/admin`) é só UI mockada — nunca executar scraping/batches OpenAI em teste.

```bash
cd frontend
npm run test:e2e       # suite mockada
npm run test:e2e:smoke # backend real (uvicorn :8001 + DB seedado)
```

---

## Code Style — JavaScript/JSX (Frontend)

### General

- React 18 functional components with hooks (`useState`, `useEffect`, `useContext`)
- Vite bundler, Tailwind CSS for styling
- `.jsx` file extension (no TypeScript)

### Components

- PascalCase file names: `NavBar.jsx`, `AuthModal.jsx`, `Pagination.jsx`
- Default exports for page components; named exports for context providers
- Props destructuring in function signature: `const Component = ({ prop1, prop2 }) => {}`
- Inline Tailwind classes for styling (no CSS modules)

### State & Data

- Auth state via React Context (`AuthContext`) + `localStorage`
- API calls via Axios instance from `services/api.js`
- No Redux or state management library

### Naming

- **Components**: PascalCase — `Dashboard`, `Biblioteca`, `MetricCard`
- **Functions/variables**: camelCase — `fetchData`, `accessToken`
- **Constants**: camelCase or UPPER_SNAKE_CASE for true constants
- **CSS classes**: Tailwind utility classes (no custom CSS files)

---

## Commits

- ⚠️ **Arquivos LFS NUNCA entram em commit, a menos que o usuário peça explicitamente** (`*.db`, `academic_data.db`, `chroma_db/**`). Vale também quando o pedido é "commitar tudo" / "commitar a árvore de trabalho": `.db` e `chroma_db/` modificados ficam fora. Antes de todo commit, `git diff --cached --name-only | grep -E '\.db$|chroma_db/'` deve sair vazio. Produção usa o próprio `academic_data.db` do servidor — commitar o `.db` não atualiza nada lá e pode quebrar o `git pull` do deploy ou sobrescrever dados reais.
- Keep subjects short and objective: max ~72 chars, Portuguese, one subject per commit, no fluff.
- Good: `Adiciona filtro server-side em thematic-data`, `Corrige lockfile do frontend`
- Bad: `Persistido IPG/topologia em banco com lookup por pagina, testes divididos e fixes de frontend` (long, 3 subjects in one)
- Merges from `close-task` use `git merge --no-ff <branch> -m "<short subject>"`.
- Inspect `git status` / `git diff` before committing; never commit secrets (`.env` is untracked).
- **Assistentes de IA não são coautores**: nunca adicionar trailers `Co-Authored-By` (nem equivalentes) referenciando Claude ou qualquer outro assistente de IA em commits, merges ou descrições de PR. A autoria dos commits é somente de quem os fez.
- **Nunca commitar nada no Git LFS**: não adicionar/alterar arquivos rastreados pelo LFS (`*.db`, `academic_data.db`, `chroma_db/**`) em commits. Bancos de dados (`academic_data.db`, `chroma_db/`, qualquer `*.db`) **não** entram em commits nem em push, a menos que o usuário peça explicitamente. Faça `git add` por arquivo (nunca `git add -A` / `git add .`) e confira `git status` antes de commitar.

---

## Response Guidelines

AI responses in this project must be **objective and pragmatic**:
- Answer directly and concisely; no unnecessary preamble or fluff.
- Focus on actionable information and concrete solutions.
- Avoid tangential explanations unless explicitly requested.

---

## Key Domain Concepts

- **PPG**: Programa de Pós-Graduação (postgraduate program)
- **Capes**: Brazilian higher education evaluation agency (grades 3-7)
- **Palavras-chave**: Keywords (semicolon-separated in DB)
- **Resumo**: Abstract
- **Orientador/Coorientador**: Advisor/Co-advisor
- **TF-IDF**: Term Frequency–Inverse Document Frequency vectorization
- **Embeddings IA**: OpenAI-generated semantic vectors (1536 dims)
- **PCA**: Principal Component Analysis for 3D coordinate reduction
- **K-Means**: Clustering algorithm used for thematic grouping
- **Publicação**: Master or doctor thesis scraped from a postgraduate program
- **Referência / Citação**: Reference/citation used by a given publication

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
