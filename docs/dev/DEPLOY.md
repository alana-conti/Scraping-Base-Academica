# Execução, Docker e Deploy

Guia técnico para rodar o sistema localmente, subir via Docker e publicar em produção. Para o caminho mínimo de execução, veja o [README](../../README.md); para convenções de código e fluxo de trabalho, veja o [AGENTS.md](../../AGENTS.md).

---

## 1. Pré-requisitos

| Modo | Requisitos |
|------|------------|
| **Docker (recomendado / produção)** | Docker 24+ e Docker Compose v2 |
| **Manual (dev local)** | Python 3.12+ e Node.js 18+ |

---

## 2. Configuração do ambiente (`.env`)

O sistema utiliza variáveis de ambiente via `.env` (carregado tanto no modo manual quanto no Docker via `env_file`).

1. Duplique o exemplo:
   ```bash
   cp .env.example .env
   ```
2. Edite `.env`:
   ```ini
   # OpenAI
   OPENAI_API_KEY=sua_chave_real_aqui
   OPENAI_MODEL=text-embedding-3-large

   # JWT
   SECRET_KEY=sua_chave_secreta_criptografica_aqui
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=480

   # OpenAlex (obrigatório para evidência/expansão 2.x)
   OPENALEX_API_KEY=sua_chave_openalex_aqui

   # Opcional: override do banco (Docker usa default sqlite:////app/academic_data.db)

   # Opcional: só usado no build do frontend (ver docker-compose.yml)
   # VITE_API_URL=http://localhost:8000
   ```

> **Docker**: o compose lê `.env` automaticamente e o frontend injeta `VITE_API_URL` no **build** (`args` no `docker-compose.yml`). Para produção com domínio, troque `VITE_API_URL` para `https://api.seudominio.com` e faça rebuild.

---

## 3. Opção A — Via Docker (recomendado)

Sobe API + SPA com um comando. O banco `academic_data.db` (~114 MB, Git LFS) e os vetores `./chroma_db` (~575 MB, Git LFS) são montados via **bind mount** — host e container compartilham os mesmos arquivos.

> ⚠️ O `academic_data.db` do LFS é só para **desenvolvimento**. Produção usa o próprio `academic_data.db` do servidor (com usuários e logs reais), que nunca é atualizado pelo LFS. Nunca commitar `*.db` / `chroma_db/` sem pedido explícito.

```bash
# 1. Configure o .env
cp .env.example .env
# edite OPENAI_API_KEY, SECRET_KEY, OPENALEX_API_KEY

# 2. Suba toda a aplicação (ou use Makefile: make dev-d)
docker compose up --build -d
# dev via Makefile (recomendado):
make dev-d                 # VITE_API_URL=http://localhost:8001 ... up -d --build

# 3. Acompanhe logs e healthchecks
docker compose logs -f
docker compose ps
make health                # ou curl direto:
curl -f http://localhost:8001/   # API -> {"message":"Academic Scraper API is running"}
curl -f http://localhost:5173/   # SPA (Nginx)

# 4. Parar
docker compose down        # dados persistem no arquivo local
make down                  # alias
```

**Portas**: backend `8001:8001` (`${BACKEND_PORT:-8001}:8001`), frontend `5173:80` (`${FRONTEND_PORT:-5173}:80` via Nginx). Para não conflitar com um Nginx global já na `80/443`, mantenha `5173`/`8001` e faça o Nginx global fazer `proxy_pass`:

```nginx
# /etc/nginx/sites-enabled/app.conf (host)
server {
  listen 443 ssl; server_name app.seudominio.com;
  location / { proxy_pass http://127.0.0.1:5173; proxy_set_header Host $host; }
  location /api/ { proxy_pass http://127.0.0.1:8001/; } # se usar VITE_API_URL relativo
}
```

### Build de produção com domínio

Recomendado via Makefile:

```bash
make build                 # bake com https://api.academic-base.guivi.tech + push p/ Hub
make prod                  # no servidor: pull + up -d (sem rebuild)

# Equivalente manual:
BUILDKIT_INLINE_CACHE=1 VITE_API_URL=https://api.academic-base.guivi.tech VITE_FRONTEND_URL=https://academic-base.guivi.tech \
  docker compose build frontend
VITE_API_URL=https://api.academic-base.guivi.tech VITE_FRONTEND_URL=https://academic-base.guivi.tech \
  docker compose up -d
```

### Notas Docker

- `backend/Dockerfile` usa `python:3.12-slim-bookworm`, instala `pt_core_news_lg` (fallback `sm`), **sem** `playwright/browsers` (~900 MB vs 2.1 GB). Para scrapers com browser, descomente `playwright install` no Dockerfile.
- `frontend/Dockerfile` é multi-stage `node:20-alpine` → `nginx:1.27-alpine` com `try_files` para SPA, `gzip` e cache `1y` para assets.
- SQLite WAL (`academic_data.db-wal`/`-shm`) fica efêmero no writable layer quando só o arquivo é montado; aceitável para leitura >> escrita. Para persistir WAL, troque no compose para montar o diretório: `./:/app/host_data` + `DATABASE_URL=sqlite:////app/host_data/academic_data.db`.

---

## 4. Opção B — Manual via Node + Python (dev local)

### 4.1. Backend

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Windows CMD:
.venv\Scripts\activate.bat
# Linux/Mac:
source .venv/bin/activate

pip install -r backend/requirements.txt
python -m spacy download pt_core_news_lg  # ou pt_core_news_sm para imagem leve

# A partir da raiz:
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8001
```

API em `http://localhost:8001` (`/docs` para Swagger).

### 4.2. Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (Vite)
# ou
npm run build && npm run preview  # preview da build de produção
```

> No modo manual o frontend lê `VITE_API_URL` de `.env` do Vite ou cai em `http://localhost:8001` (`frontend/src/services/api.js:3`). Crie `frontend/.env` com `VITE_API_URL=http://localhost:8001` se precisar sobrescrever.

---

## 5. Makefile — Atalhos Docker

O `Makefile` unifica os fluxos `dev` / `build` (prod) / `prod` (deploy) sobre o **mesmo** `docker-compose.yml`, parametrizado via `VITE_API_URL`, `VITE_FRONTEND_URL`, `BACKEND_PORT`, `FRONTEND_PORT` (defaults = `http://localhost:8001` / `http://localhost:5173`).

Domínios de produção (bake em build-time do Vite): front `https://academic-base.guivi.tech`, back `https://api.academic-base.guivi.tech` — imagens `guideschamps/scraper-backend:latest` e `guideschamps/scraper-frontend:latest` no Docker Hub.

```bash
make help          # lista todos os targets + env resolvido
make dev           # DEV foreground: up --build (localhost:8001/5173)
make dev-d         # DEV detached (-d) + ps   (aliases: dev-detached, up)
make dev-build     # DEV rebuild --no-cache + recreate
make build         # PROD bake (com cache, https://*.guivi.tech) + push p/ Hub (requer docker login; FRESH=1 p/ rebuild total)
make prod          # PROD deploy: pull + up -d (sem rebuild) — use no servidor
make config-dev    # docker compose config resolvido em DEV
make config-prod   # docker compose config resolvido em PROD
make logs / ps / health / down / clean
```

| Comando | O que faz |
|---------|-----------|
| `make dev` | `VITE_API_URL=http://localhost:8001 ... docker compose up --build` (build local) |
| `make build` | `BUILDKIT_INLINE_CACHE=1 VITE_API_URL=https://api.academic-base.guivi.tech ... docker compose build && docker push ...` |
| `make prod` | `... docker compose pull && docker compose up -d --remove-orphans` com `PROD_ENV` |
| `make prod-restart` | `pull + up -d --force-recreate` |
| `make build-frontend` / `build-backend` | build + push só de um serviço |

Overrides: `make build TAG=v1.2`, `BACKEND_PORT=8001 FRONTEND_PORT=5173 make dev`, `REGISTRY=meuuser make build`. `make check-env` valida `.env` + `academic_data.db` + `docker info`.

> Equivalente manual sem Makefile: `VITE_API_URL=http://localhost:8001 docker compose up --build` (dev) e `BUILDKIT_INLINE_CACHE=1 VITE_API_URL=https://api.academic-base.guivi.tech docker compose build && docker push` + `docker compose pull && docker compose up -d` (prod).

---

## 6. Migrações de banco

Toda mudança de schema é uma revisão Alembic (`backend/alembic/versions/`). O backend roda `alembic upgrade head` ao iniciar (`command` no `docker-compose.yml`), então o deploy aplica as revisões pendentes; se falhar, o container não sobe e a CD falha no health check. O fluxo obrigatório (validação em banco scratch, `make migrate-check`, `make migrate-diff`) está descrito em [AGENTS.md](../../AGENTS.md#alembic-schema-changes--mandatory-workflow).
