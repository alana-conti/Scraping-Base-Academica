# Scraping-Base-Academica — Makefile
# ---------------------------------------------------------------------------
# Unifica os fluxos dev / build (prod) / prod (deploy) em torno de um único
# docker-compose.yml.  O compose já está parametrizado via variáveis:
#   VITE_API_URL, VITE_FRONTEND_URL, BACKEND_PORT, FRONTEND_PORT
# com defaults para dev (localhost:8001 / localhost:5173).
#
# Produção:
#   front -> https://academic-base.guivi.tech
#   back  -> https://api.academic-base.guivi.tech
#
# Uso rápido:
#   make dev        # sobe stack dev (build local nativo, hot logs)
#   make dev-d      # sobe stack dev detached (arch nativa)
#   make build      # builda linux/amd64 com valores de produção e push p/ Docker Hub
#   make prod       # pull + up com valores de produção (sem rebuild)
#
# Todos os targets exibem o comando real antes de executar (--dry-run com -n).
# ---------------------------------------------------------------------------

REGISTRY            ?= guideschamps
BACKEND_IMAGE       := $(REGISTRY)/scraper-backend
FRONTEND_IMAGE      := $(REGISTRY)/scraper-frontend
TAG                ?= latest
PLATFORM           ?= linux/amd64

# Domínios de produção (Vite injeta em build-time; backend lê em runtime p/ CORS/logs)
PROD_VITE_API_URL       ?= https://api.academic-base.guivi.tech
PROD_VITE_FRONTEND_URL  ?= https://academic-base.guivi.tech
# Umami Cloud (analytics de tráfego): ID do site em cloud.umami.is > Settings > Websites.
# Não é segredo (vai no JS público). Vazio = tracking desligado. Dev nunca envia.
PROD_UMAMI_WEBSITE_ID   ?= cbc33a7a-d5da-4dfc-88f4-557dac4fdd23
PROD_UMAMI_DOMAINS      ?= academic-base.guivi.tech

# Defaults de desenvolvimento
DEV_VITE_API_URL       ?= http://localhost:8001
DEV_VITE_FRONTEND_URL  ?= http://localhost:5173

# Portas no host (mapeadas para 8001 e 80 dentro dos containers)
BACKEND_PORT   ?= 8001
FRONTEND_PORT  ?= 5173

COMPOSE        ?= docker compose
COMPOSE_FILE   ?= docker-compose.yml

# Env prefixes — reutilizados nos recipes para não duplicar strings
DEV_ENV  := VITE_API_URL=$(DEV_VITE_API_URL) VITE_FRONTEND_URL=$(DEV_VITE_FRONTEND_URL) BACKEND_PORT=$(BACKEND_PORT) FRONTEND_PORT=$(FRONTEND_PORT)
PROD_ENV := VITE_API_URL=$(PROD_VITE_API_URL) VITE_FRONTEND_URL=$(PROD_VITE_FRONTEND_URL) VITE_UMAMI_WEBSITE_ID=$(PROD_UMAMI_WEBSITE_ID) VITE_UMAMI_DOMAINS=$(PROD_UMAMI_DOMAINS) BACKEND_PORT=$(BACKEND_PORT) FRONTEND_PORT=$(FRONTEND_PORT)

.DEFAULT_GOAL := help

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
.PHONY: help check-env

help: ## Mostra esta ajuda
	@printf "\n\033[1mScraping-Base-Academica\033[0m — make help\n\n"
	@printf "  \033[2mcompose file:\033[0m %s\n" "$(COMPOSE_FILE)"
	@printf "  \033[2mregistry:\033[0m     %s  (images: %s:%s, %s:%s)\n" "$(REGISTRY)" "$(BACKEND_IMAGE)" "$(TAG)" "$(FRONTEND_IMAGE)" "$(TAG)"
	@printf "  \033[2mdev:\033[0m          API=%s  FRONT=%s  ports %s->8001, %s->80  (arch nativa)\n" "$(DEV_VITE_API_URL)" "$(DEV_VITE_FRONTEND_URL)" "$(BACKEND_PORT)" "$(FRONTEND_PORT)"
	@printf "  \033[2mprod:\033[0m         API=%s  FRONT=%s  (bake %s)\n\n" "$(PROD_VITE_API_URL)" "$(PROD_VITE_FRONTEND_URL)" "$(PLATFORM)"
	@awk 'BEGIN {FS = ":.*## *"} /^[a-zA-Z0-9_\/ -]+:.*##/ {printf "  \033[36m%-24s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@printf "\n\033[2mExemplos:\033[0m\n"
	@printf "  make dev              # dev foreground (Ctrl+C para parar)\n"
	@printf "  make dev-d && make logs\n"
	@printf "  make build            # build prod + push (requer docker login)\n"
	@printf "  make prod             # pull prod + up -d (servidor)\n"
	@printf "  make config-prod      # inspeciona compose resolvido em prod\n\n"

check-env: ## Valida .env e academic_data.db
	@test -f .env || (echo "ERRO: .env não encontrado. Copie: cp .env.example .env e preencha OPENAI_API_KEY, SECRET_KEY, OPENALEX_API_KEY" && exit 1)
	@test -f academic_data.db || echo "AVISO: academic_data.db não encontrado no host. O container criará um DB vazio (útil só p/ dev sem dados)."
	@docker info >/dev/null 2>&1 || (echo "ERRO: Docker daemon não está acessível. Inicie o Docker Desktop / dockerd." && exit 1)
	@$(COMPOSE) version >/dev/null 2>&1 || (echo "ERRO: 'docker compose' não encontrado. Atualize para Docker 24+ / Compose v2." && exit 1)

# ---------------------------------------------------------------------------
# DEV — build local, valores de localhost
# ---------------------------------------------------------------------------
.PHONY: dev dev-d dev-detached up dev-build dev-rebuild down logs logs-backend logs-frontend ps health config config-dev restart

dev: check-env ## Sobe stack DEV em foreground (build local, localhost:8001/5173)
	@echo ">> DEV up --build (API=$(DEV_VITE_API_URL) FRONT=$(DEV_VITE_FRONTEND_URL))"
	$(DEV_ENV) $(COMPOSE) up --build

dev-d dev-detached up: check-env ## Sobe stack DEV detached (-d) com build
	@echo ">> DEV up -d --build"
	$(DEV_ENV) $(COMPOSE) up -d --build
	@echo ">> DEV pronto: backend http://localhost:$(BACKEND_PORT)/  frontend http://localhost:$(FRONTEND_PORT)/"
	@$(MAKE) --no-print-directory ps

dev-build dev-rebuild: check-env ## Força rebuild DEV sem cache (--no-cache)
	@echo ">> DEV build --no-cache"
	$(DEV_ENV) $(COMPOSE) build --no-cache
	$(DEV_ENV) $(COMPOSE) up -d --force-recreate
	@$(MAKE) --no-print-directory ps

down: ## Derruba stack (mantém academic_data.db; remove orphans)
	$(COMPOSE) down --remove-orphans

restart: check-env ## Reinicia stack DEV (down + up -d --build)
	$(DEV_ENV) $(COMPOSE) down --remove-orphans
	$(DEV_ENV) $(COMPOSE) up -d --build
	@$(MAKE) --no-print-directory ps

logs: ## Logs de todos os serviços (follow)
	$(COMPOSE) logs -f --tail=200

logs-backend: ## Logs só do backend
	$(COMPOSE) logs -f --tail=200 backend

logs-frontend: ## Logs só do frontend
	$(COMPOSE) logs -f --tail=200 frontend

ps: ## Status dos containers (docker compose ps)
	$(COMPOSE) ps -a

health: ## Checa healthcheck + curl nos endpoints locais
	@echo ">> compose ps"
	@$(COMPOSE) ps
	@echo ""
	@echo ">> backend  http://localhost:$(BACKEND_PORT)/"
	@curl -fsS http://localhost:$(BACKEND_PORT)/ 2>&1 | head -c 300; echo ""
	@echo ">> frontend http://localhost:$(FRONTEND_PORT)/"
	@curl -fsSI http://localhost:$(FRONTEND_PORT)/ 2>&1 | head -n 5 || true

config: config-dev ## Alias p/ config-dev

config-dev: ## Mostra compose resolvido em DEV (interpolação de variáveis)
	$(DEV_ENV) $(COMPOSE) config

# ---------------------------------------------------------------------------
# BUILD — produção: build com domínios prod e push p/ Docker Hub (linux/amd64)
# Cache de layers: `cache_from` no compose + BUILDKIT_INLINE_CACHE=1 fazem o
# rebuild reaproveitar pip/npm da :latest publicada. O primeiro build após
# esta mudança ainda é cheio (imagens antigas não têm metadados de cache).
# FRESH=1 → rebuild total sem cache (ex.: suspeita de cache envenenado).
# ---------------------------------------------------------------------------
.PHONY: build build-backend build-frontend push login config-prod

build: check-env ## Builda imagens de PRODUÇÃO (Vite bake, $(PLATFORM)) + push p/ Docker Hub (com cache; FRESH=1 p/ rebuild total)
	@echo ">> BUILD produção [$(PLATFORM)]"
	@echo "   VITE_API_URL=$(PROD_VITE_API_URL)"
	@echo "   VITE_FRONTEND_URL=$(PROD_VITE_FRONTEND_URL)"
	@echo "   UMAMI_WEBSITE_ID=$(if $(PROD_UMAMI_WEBSITE_ID),$(PROD_UMAMI_WEBSITE_ID),(vazio — tracking desligado))"
	@echo "   images: $(BACKEND_IMAGE):$(TAG), $(FRONTEND_IMAGE):$(TAG)"
	@docker buildx version >/dev/null 2>&1 || (echo "ERRO: docker buildx não encontrado" && exit 1)
	BUILDKIT_INLINE_CACHE=1 DOCKER_DEFAULT_PLATFORM=$(PLATFORM) $(PROD_ENV) $(COMPOSE) build $(if $(FRESH),--no-cache)
	@echo ">> docker push $(BACKEND_IMAGE):$(TAG) [$(PLATFORM)]"
	docker push $(BACKEND_IMAGE):$(TAG)
	@echo ">> docker push $(FRONTEND_IMAGE):$(TAG) [$(PLATFORM)]"
	docker push $(FRONTEND_IMAGE):$(TAG)
	@echo ">> BUILD + PUSH concluídos [$(PLATFORM)]."

build-backend: check-env ## Builda só backend com env de produção (linux/amd64, com cache)
	BUILDKIT_INLINE_CACHE=1 DOCKER_DEFAULT_PLATFORM=$(PLATFORM) $(PROD_ENV) $(COMPOSE) build $(if $(FRESH),--no-cache) backend
	docker push $(BACKEND_IMAGE):$(TAG)

build-frontend: check-env ## Builda só frontend com Vite prod bake (linux/amd64, com cache)
	BUILDKIT_INLINE_CACHE=1 DOCKER_DEFAULT_PLATFORM=$(PLATFORM) $(PROD_ENV) $(COMPOSE) build $(if $(FRESH),--no-cache) frontend
	docker push $(FRONTEND_IMAGE):$(TAG)

push: ## Push das duas imagens já buildadas (sem rebuild)
	docker push $(BACKEND_IMAGE):$(TAG)
	docker push $(FRONTEND_IMAGE):$(TAG)

login: ## docker login no Docker Hub (interativo)
	docker login

config-prod: ## Mostra compose resolvido em PROD
	$(PROD_ENV) $(COMPOSE) config

# ---------------------------------------------------------------------------
# PROD — deploy: pull do Hub + up com valores de produção (sem build)
# ---------------------------------------------------------------------------
.PHONY: prod prod-d prod-pull prod-up prod-down prod-logs prod-ps prod-restart prod-update

prod prod-d: check-env ## Deploy PROD: pull do Hub + up -d (api/front com https://*.guivi.tech)
	@echo ">> PROD pull (registry: $(REGISTRY))"
	$(PROD_ENV) $(COMPOSE) pull
	@echo ">> PROD up -d --remove-orphans"
	$(PROD_ENV) $(COMPOSE) up -d --remove-orphans
	@echo ">> PROD pronto"
	@echo "   front -> $(PROD_VITE_FRONTEND_URL)  (host:$(FRONTEND_PORT)->80)"
	@echo "   back  -> $(PROD_VITE_API_URL)  (host:$(BACKEND_PORT)->8001)"
	@$(PROD_ENV) $(COMPOSE) ps
	@echo ""
	@echo "   Dica: atrás de Nginx/Caddy externo faça proxy_pass para 127.0.0.1:$(FRONTEND_PORT) e :$(BACKEND_PORT)"

prod-pull: check-env ## Só pull das imagens de produção
	$(PROD_ENV) $(COMPOSE) pull

prod-up: check-env ## Só up -d em PROD (sem pull)
	$(PROD_ENV) $(COMPOSE) up -d --remove-orphans
	@$(PROD_ENV) $(COMPOSE) ps

prod-down: ## Derruba stack PROD (mesmo compose, com env prod p/ nomes)
	$(PROD_ENV) $(COMPOSE) down --remove-orphans

prod-logs: ## Logs em PROD (follow)
	$(PROD_ENV) $(COMPOSE) logs -f --tail=200

prod-ps: ## Status em PROD
	$(PROD_ENV) $(COMPOSE) ps -a

prod-restart: check-env ## Reinicia stack PROD (pull + up -d --force-recreate)
	$(PROD_ENV) $(COMPOSE) pull
	$(PROD_ENV) $(COMPOSE) up -d --force-recreate --remove-orphans
	@$(PROD_ENV) $(COMPOSE) ps

prod-update: prod-restart ## Alias p/ prod-restart (pull + recreate)

# ---------------------------------------------------------------------------
# DB — Alembic (fluxo de DEV no academic_data.db local). Produção usa o próprio
# academic_data.db do servidor (NÃO vem do LFS — nunca commitar o .db sem pedido
# explícito) e roda `alembic upgrade head` no start do backend (docker-compose.yml).
# ---------------------------------------------------------------------------
.PHONY: migrate migrate-new migrate-check migrate-diff db-scratch

ALEMBIC ?= .venv/bin/alembic -c backend/alembic.ini
MSG ?= schema change

migrate: ## Aplica revisions pendentes no .db local de trabalho (DEV)
	$(ALEMBIC) upgrade head

migrate-new: ## Nova revision por autogenerate (uso: make migrate-new MSG="add coluna X")
	$(ALEMBIC) revision --autogenerate -m "$(MSG)"

migrate-check: ## Gate estrutural: banco carimbado em head único (falha caso contrário)
	@test -n "$$($(ALEMBIC) current 2>/dev/null)" || (echo "ERRO: banco sem stamp. Rode: $(ALEMBIC) stamp head" && exit 1)
	@test "$$($(ALEMBIC) heads 2>/dev/null | wc -l)" -eq 1 || (echo "ERRO: múltiplos heads. Faça merge das revisions." && exit 1)
	@echo ">> migrate-check ok: $$($(ALEMBIC) current 2>/dev/null)"

migrate-diff: ## Detector de drift models-vs-banco (informativo; ver drifts conhecidos na baseline)
	$(ALEMBIC) check

db-scratch: ## Banco de teste p/ rodar revisions (vazio até a 1ª revision real; não commitar)
	rm -f academic_data.scratch.db
	DATABASE_URL="sqlite:///./academic_data.scratch.db" $(ALEMBIC) upgrade head
	@echo ">> scratch pronto: academic_data.scratch.db (não commitar)"

# ---------------------------------------------------------------------------
# ChromaDB — embeddings fora do SQLite (persistido em ./chroma_db, via LFS)
# ---------------------------------------------------------------------------
.PHONY: chroma-migrate chroma-validate chroma-count

chroma-migrate: ## Migra vetores do SQLite p/ ChromaDB (com validação)
	.venv/bin/python backend/scripts/migrate_embeddings_to_chroma.py

chroma-validate: ## Só valida ChromaDB vs SQLite (contagem + spot-check)
	.venv/bin/python backend/scripts/migrate_embeddings_to_chroma.py --validate-only

chroma-count: ## Contagem de vetores por coleção
	.venv/bin/python -c "from backend.vectorstore.client import count; [print(f'{e}/{d}: {count(e,d)}') for e,d in [('ai','completo'),('tfidf','completo'),('ai','reduzido'),('tfidf','reduzido'),('tfidf','pares')]]"

# ---------------------------------------------------------------------------
# Frontend E2E — Playwright (ver docs/E2E_TESTS.md)
# test-e2e = suite mockada; test-e2e-smoke = backend real em :8001 + DB seedado
# ---------------------------------------------------------------------------
.PHONY: test-e2e test-e2e-ui test-e2e-smoke

test-e2e: ## Roda suite E2E mockada (frontend/e2e, projeto `e2e`)
	cd frontend && npm run test:e2e

test-e2e-ui: ## Roda E2E em modo interativo (playwright --ui)
	cd frontend && npm run test:e2e:ui

test-e2e-smoke: ## Smoke com backend real (projeto `smoke`; exige uvicorn :8001 + DB seedado)
	cd frontend && npm run test:e2e:smoke

# ---------------------------------------------------------------------------
# Limpeza / utilitários
# ---------------------------------------------------------------------------
.PHONY: clean clean-all prune shell-backend shell-frontend

clean: ## Remove containers e rede (mantém imagens e academic_data.db)
	$(COMPOSE) down --remove-orphans

clean-all: ## Remove containers, imagens locais do projeto e volumes anônimos (NÃO apaga academic_data.db que é bind mount)
	$(COMPOSE) down --remove-orphans --volumes --rmi local
	@echo ">> clean-all concluído. academic_data.db preservado (bind mount)."

prune: ## Prune global de sistema Docker (cuidado: remove tudo não usado)
	@echo ">> docker system prune -f"
	docker system prune -f
	@echo ">> docker volume prune -f (opcional)"
	@printf "Prunar volumes nomeados? [y/N] "; read ans; \
	if [ "$$ans" = "y" ] || [ "$$ans" = "Y" ]; then docker volume prune -f; fi

shell-backend: ## Shell no container backend (sh)
	docker exec -it scraping-backend sh

shell-frontend: ## Shell no container frontend (sh)
	docker exec -it scraping-frontend sh
