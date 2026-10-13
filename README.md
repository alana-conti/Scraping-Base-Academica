# Scraping e Análise de Teses e Dissertações

Este sistema é uma plataforma de coleta, gestão, processamento de linguagem natural e visualização interativa da produção acadêmica de Programas de Pós-Graduação brasileiros da área PLURD relacionados à questão regional.

A plataforma coleta teses e dissertações em repositórios institucionais, organiza os metadados em banco relacional e aplica técnicas de PLN para representar títulos, resumos e palavras-chave em formato vetorial. A partir dessas representações, o sistema permite busca semântica, visualizações tridimensionais, agrupamentos por K-Means, análise de coesão/proximidade semântica e exploração comparativa da produção científica por universidade, programa, região, período e outros metadados.

---

## 🏗 Arquitetura do Sistema

O projeto é estruturado em dois componentes principais integrados por uma API RESTful:

### 🔙 Backend (`/backend`)
Construído em **Python 3.12+** utilizando o framework **FastAPI**. É responsável pela execução paralela e assíncrona dos scrapers, pelo pipeline de processamento NLP/Embeddings e pelo gerenciamento da persistência de dados.

*   **FastAPI**: Servidor web assíncrono de alto desempenho.
*   **SQLAlchemy & SQLite**: ORM para persistência local (banco relacional `academic_data.db` gerenciado com Git LFS).
*   **spaCy & NLTK**: Pré-processamento linguístico (tokenização, remoção de stopwords/símbolos e lematização).
*   **Scikit-Learn**: Cálculo estatístico de representação vetorial (**TF-IDF**), redução de dimensionalidade (**PCA** para 3D) e algoritmo de agrupamento **K-Means**.
*   **OpenAI API**: Geração de embeddings semânticos de alta qualidade (1536 dimensões) via processamento em Batch. *(Nota: O envio de lotes para a API do Vision Fallback de extração de referências em PDFs escaneados/imagem está temporariamente suspenso para otimização de custos; as publicações correspondentes são apenas registradas com o status `PENDING_VISION_FALLBACK` para futuro processamento).*
*   **Segurança (JWT & Bcrypt)**: Autenticação baseada em JWT (`python-jose`) com criptografia de senhas (`bcrypt`).

### 🖥 Frontend (`/frontend`)
Uma Single Page Application (SPA) responsiva construída em **React** com empacotamento pelo **Vite** e estilizada com **Tailwind CSS**.

*   **Recharts**: Visualização gráfica das estatísticas gerais (distribuição CAPES, anos, regiões).
*   **Plotly (React Plotly)**: Renderização tridimensional e interativa do espaço vetorial (clusters 3D por TF-IDF e OpenAI).
*   **React Force Graph**: Modelagem de redes de proximidade inter-programa (centróides semânticos).
*   **lucide-react**: Conjunto moderno de ícones de interface.
*   **Axios**: Gerenciamento de requisições HTTP para a API.

---

## 🔌 Repositórios e Scrapers Suportados

Atualmente, o sistema conta com **28 scrapers** especializados configurados em `backend/scrapers/`, permitindo a coleta estruturada de dados das seguintes instituições:

| Universidade | Sigla | Tipo de Scraper / Repositório |
| :--- | :--- | :--- |
| Universidade Regional de Blumenau | FURB | OAI-PMH / DSpace |
| Centro Federal de Educação Tecnológica Celso Suckow da Fonseca | CEFET | DSpace |
| Faculdades Integradas de Taquara | FACCAT | DSpace |
| Pontifícia Universidade Católica de Goiás | PUC GOIÁS | DSpace |
| Universidade Candido Mendes | UCAM | DSpace |
| Universidade Estadual do Maranhão | UEMA | DSpace |
| Universidade Estadual de Minas Gerais | UEMG | DSpace |
| Universidade Estadual de Mato Grosso do Sul | UEMS | DSpace |
| Universidade Estadual da Paraíba | UEPB | DSpace |
| Universidade Federal Fluminense | UFF | DSpace |
| Universidade Federal do Norte do Tocantins | UFNT | DSpace |
| Universidade Federal do Rio Grande do Sul | UFRGS | DSpace |
| Universidade Federal do Rio de Janeiro (Pré-2018) | UFRJ | DSpace (Custom) |
| Universidade Federal do Rio de Janeiro (Pós-2018) | UFRJ | Pantheon |
| Universidade Federal do Rio Grande do Norte | UFRN | DSpace |
| Universidade Federal do Tocantins | UFT | DSpace |
| Universidade do Contestado | UNC | DSpace |
| Centro Universitário Alves Faria | UNIALFA | DSpace |
| Universidade Salvador | UNIFACS | DSpace |
| Universidade Federal do Sul e Sudeste do Pará | UNIFESSPA | DSpace |
| Universidade Regional do Noroeste do Estado do RS | UNIJUÍ | DSpace |
| Universidade Estadual do Oeste do Paraná | UNIOESTE | DSpace |
| Universidade de Santa Cruz do Sul | UNISC | DSpace |
| Universidade de Taubaté | UNITAU | DSpace |
| Universidade do Vale do Paraíba | UNIVAP | DSpace |
| Universidade Tecnológica Federal do Paraná | UTFPR | DSpace |

---

## 📂 Estrutura de Pastas Simplificada

```
/
├── backend/                  # Código-fonte da API Python (FastAPI)
│   ├── database/             # Conexões, modelos SQLAlchemy e operações CRUD
│   ├── scrapers/             # Módulos e scrapers das 28 instituições
│   ├── utils/                # Utilitários e tarefas batch de IA
│   ├── main.py               # Ponto de entrada da API e definição de rotas
│   ├── requirements.txt      # Dependências Python do backend
│   └── Dockerfile            # Imagem Python 3.12 + spaCy (sem browsers)
├── frontend/                 # Interface React SPA
│   ├── src/
│   │   ├── components/       # Componentes reutilizáveis de interface
│   │   ├── contexts/         # Contexto de Autenticação (AuthContext)
│   │   ├── pages/            # Telas da aplicação (Dashboard, Analises, Vetorizacao, Biblioteca, etc.)
│   │   └── services/         # Configurações de API e Axios (VITE_API_URL)
│   ├── Dockerfile            # Multi-stage Node 20 -> Nginx 1.27 (SPA)
│   ├── nginx.conf            # SPA fallback + gzip + cache
│   ├── package.json          # Dependências do frontend
│   └── tailwind.config.js    # Configuração de estilos Tailwind
├── docker-compose.yml        # Orquestra backend (8001) + frontend (5173:80) — parametrizado (VITE_API_URL, VITE_FRONTEND_URL, BACKEND_PORT, FRONTEND_PORT)
├── Makefile                  # Atalhos dev / build (prod bake) / prod (pull deploy) — ver seção Makefile
├── .dockerignore             # Otimiza contexto do backend (ignora DB + chroma_db)
├── run_backend_local.bat     # Execução rápida do Backend no Windows (manual)
├── run_frontend.bat          # Execução rápida do Frontend no Windows (manual)
└── academic_data.db          # Banco de dados SQLite relacional (LFS, bind mount)
```

---

## 🔑 Configuração do Ambiente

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
   # Para Postgres futuro: DATABASE_URL=postgresql+psycopg2://user:pass@db:5432/app

   # Opcional: só usado no build do frontend (ver docker-compose.yml)
   # VITE_API_URL=http://localhost:8000
   ```

> **Docker**: o compose lê `.env` automaticamente e o frontend injeta `VITE_API_URL` no **build** (`args` no `docker-compose.yml`). Para produção com domínio, troque `VITE_API_URL` para `https://api.seudominio.com` e faça rebuild.

---

## 🚀 Como Executar o Projeto

### Pré-requisitos

| Modo | Requisitos |
|------|------------|
| **Docker (recomendado / produção)** | Docker 24+ e Docker Compose v2 |
| **Manual (dev local)** | Python 3.12+ e Node.js 18+ |

### Opção A — Via Docker (recomendado)

Sobe API + SPA com um comando. O banco `academic_data.db` (~114 MB, Git LFS) e os vetores `./chroma_db` (~575 MB, Git LFS) são montados via **bind mount** — host e container compartilham os mesmos arquivos.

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

**Build de produção com domínio** (recomendado via Makefile):
```bash
make build                 # bake com https://api.academic-base.guivi.tech + push p/ Hub
make prod                  # no servidor: pull + up -d (sem rebuild)

# Equivalente manual:
BUILDKIT_INLINE_CACHE=1 VITE_API_URL=https://api.academic-base.guivi.tech VITE_FRONTEND_URL=https://academic-base.guivi.tech \
  docker compose build frontend
VITE_API_URL=https://api.academic-base.guivi.tech VITE_FRONTEND_URL=https://academic-base.guivi.tech \
  docker compose up -d
```

**Notas Docker**:
- `backend/Dockerfile` usa `python:3.12-slim-bookworm`, instala `pt_core_news_lg` (fallback `sm`), **sem** `playwright/browsers` (~900 MB vs 2.1 GB). Para scrapers com browser, descomente `playwright install` no Dockerfile.
- `frontend/Dockerfile` é multi-stage `node:20-alpine` → `nginx:1.27-alpine` com `try_files` para SPA, `gzip` e cache `1y` para assets.
- SQLite WAL (`academic_data.db-wal`/`-shm`) fica efêmero no writable layer quando só o arquivo é montado; aceitável para leitura >> escrita. Para persistir WAL, troque no compose para montar o diretório: `./:/app/host_data` + `DATABASE_URL=sqlite:////app/host_data/academic_data.db`.

### Opção B — Manual via Node + Python (dev local)

#### 1. Backend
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
# ou no Windows:
.\run_backend_local.bat
```
API em `http://localhost:8001` (`/docs` para Swagger).

#### 2. Frontend
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (Vite)
# ou
npm run build && npm run preview  # preview da build de produção

# A partir da raiz (Windows):
.\run_frontend.bat
```

> No modo manual o frontend lê `VITE_API_URL` de `.env` do Vite ou cai em `http://localhost:8001` (`frontend/src/services/api.js:3`). Crie `frontend/.env` com `VITE_API_URL=http://localhost:8001` se precisar sobrescrever.

### Makefile — Atalhos Docker (recomendado)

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

## 📊 Módulos da Interface Visual

A aplicação web é subdividida em telas funcionais projetadas para diferentes perfis e análises:

1.  **Dashboard**: Consolida estatísticas quantitativas gerais do banco, como total de registros, distribuição regional das pesquisas, notas CAPES representativas e gráficos históricos.
2.  **Biblioteca Digital & Busca Semântica**: Exibição tabular paginada de todos os registros. Inclui pesquisa por palavras-chave tradicionais ou **busca vetorial cognitiva** (utilizando IA com relevância de similaridade de cosseno de corte `>= 0.35`). Permite o download direto de PDFs locais integrados.
3.  **Vetorização & NLP**: Painel interativo de processamento de texto. Exibe a cadeia de PLN (texto original, tokens gerados, stopwords removidas e lematização spaCy) e a renderização 3D dinâmica do espaço semântico das pesquisas por meio do Plotly.
4.  **Análises (Clusters & Semântica)**: Modelagem de clusterização (K-Means) de 2 a 7 grupos. Exibe o grafo interativo inter-cluster de forças (centróides de PPGs) e a coesão semântica interna de cada programa acadêmico.
5.  **Acessos & Favoritos**: Métricas detalhadas de acessos por publicação, termos mais procurados no sistema, cesta de análise customizada e área pessoal de artigos salvos (favoritos) por usuário.
6.  **Controle Administrativo**: Interface exclusiva para perfil `admin` para gerenciamento completo dos usuários (criação, edição e exclusão com tratamento de deleção em cascata) e controle de jobs assíncronos em lote para indexação vetorial.

---

## 📄 Licença

Este projeto utiliza licenciamento duplo:

*   **Código-fonte** (backend, frontend, scrapers, scripts): [MIT License](LICENSE) — Copyright (c) 2026 Alana Vitória Conti Deschamps. Livre para uso, modificação e distribuição, inclusive comercial, com atribuição.
*   **Dataset compilado** (`academic_data.db` e dados derivados): [CC BY 4.0](LICENSE-DATA) — Copyright (c) 2026 Alana Vitória Conti Deschamps. Livre para compartilhar e adaptar, com atribuição obrigatória.

> **Como citar:** `Dataset compilado por Alana Vitória Conti Deschamps, disponível em https://github.com/alana-conti/Scraping-Base-Academica, licenciado sob CC BY 4.0. Código licenciado sob MIT.`
> Texto legal CC BY 4.0: https://creativecommons.org/licenses/by/4.0/legalcode
