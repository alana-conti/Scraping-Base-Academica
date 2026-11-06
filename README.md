# Academic Analytics — Base de Teses e Dissertações

Base de dados e plataforma de análise da produção acadêmica de Programas de Pós-Graduação brasileiros da área PLURD (Planejamento Urbano e Regional / Demografia) relacionados à questão regional.

A plataforma reúne teses e dissertações de repositórios institucionais, organiza seus metadados e permite **buscar trabalhos por tema, comparar programas e instituições, explorar a estrutura semântica da produção e analisar o que os trabalhos citam**.

🔗 **Acesso:** <https://academic-base.guivi.tech>

> 📷 **Espaço para captura de tela** — visão geral da plataforma (`docs/img/visao-geral.png`)
<!-- ![Visão geral da plataforma](docs/img/visao-geral.png) -->

---

## 📊 A base em números

| | |
| :--- | ---: |
| Trabalhos coletados | **5.012** (4.158 dissertações e 854 teses) |
| Período coberto | **1973 – 2026** |
| Universidades com trabalhos | **25**, nas 5 regiões do país |
| Programas de Pós-Graduação (PPGs) | **27** com trabalhos coletados |
| Trabalhos com resumo | 4.855 |
| Trabalhos com link para o PDF | 4.708 |
| Referências bibliográficas extraídas | **19.324**, de 182 trabalhos |

> Os números refletem o banco no momento da última atualização deste README e crescem conforme novas coletas e processamentos.

---

## 🔎 O que você consegue fazer

### Encontrar trabalhos sobre um tema
Na **página inicial** você navega por todo o acervo em formato de tabela, filtra por tipo (teses ou dissertações) e por coluna (universidade, programa, título, autor, orientador, ano…), e baixa os resultados em **CSV ou Excel**. A busca tem dois modos:

- **Busca simples:** por palavras presentes em título, autor, orientador, resumo ou palavras-chave.
- **Busca semântica:** você descreve o tema com suas próprias palavras e o sistema retorna os trabalhos de sentido mais próximo, mesmo quando não usam os mesmos termos.

Cada registro leva ao PDF original, quando disponível.

> 📷 **Espaço para captura de tela** — página inicial com busca e tabela (`docs/img/busca.png`)
<!-- ![Busca e acervo](docs/img/busca.png) -->

### Ver o panorama da produção
A página **Análises** reúne sete visões sobre o conjunto filtrado:

| Aba | Para que serve |
| :--- | :--- |
| **Amostra** | Quantos trabalhos há por universidade, programa, região e ano. |
| **Dados por PPG** | Ficha de cada programa: nota CAPES, áreas de concentração, linhas de pesquisa e produção. |
| **Palavras-chave** | Termos mais frequentes, nuvem de palavras e termos emergentes. |
| **Temática** | Agrupamento dos trabalhos por similaridade de conteúdo (clusters) e projeção 3D do espaço conceitual. |
| **Topologia** | Posição de cada trabalho, programa, região e nota CAPES em relação ao conjunto: centralidade, densidade e integração. |
| **Referências** | Análise bibliométrica das citações extraídas dos PDFs. |
| **Tópico Específico** | Filtro avançado e "cesta" de trabalhos para investigar um assunto a fundo. |

> 📷 **Espaço para captura de tela** — aba Temática com clusters 3D (`docs/img/tematica.png`)
<!-- ![Temática](docs/img/tematica.png) -->

> 📷 **Espaço para captura de tela** — aba Topologia (`docs/img/topologia.png`)
<!-- ![Topologia](docs/img/topologia.png) -->

### Ver o que os trabalhos citam
A página **Referências** mostra redes de citação (autores e obras citados em conjunto, com destaque para os autores e obras mais centrais), a distribuição por tipo de fonte (livros, artigos, capítulos, teses, anais) e uma lista pesquisável das referências, filtrável por autor citado, título, tipo e universidade.

> 📷 **Espaço para captura de tela** — rede de citações (`docs/img/referencias.png`)
<!-- ![Referências](docs/img/referencias.png) -->

### Entender como o texto é transformado em análise
A página **Vetorização** mostra, passo a passo, como títulos, resumos e palavras-chave são limpos e convertidos em números, e permite comparar os dois métodos disponíveis (veja [Metodologia](#-metodologia-em-linguagem-simples)).

### Guardar o que importa
Com uma conta, a **Minha Biblioteca** guarda os trabalhos favoritos e as análises (cestas de trabalhos) salvas, para você retomar depois.

---

## 🙋 Como acessar e usar

1. Abra <https://academic-base.guivi.tech>.
2. A consulta ao acervo e às análises é livre. Para **salvar favoritos e análises**, clique em **Cadastre-se** no canto superior da tela e crie sua conta; ela entra com perfil de leitor.
3. Os perfis administrativos (gestão de usuários e processamento em lote) são restritos à equipe do projeto.

Para pedir acesso especial, sugerir uma instituição ou apontar um problema nos dados, abra uma *issue* no [repositório](https://github.com/alana-conti/Scraping-Base-Academica/issues).

---

## 🗂 Os dados

### De onde vêm
Os trabalhos são coletados dos **repositórios institucionais** das próprias universidades (em sua maioria DSpace). Cada registro traz: tipo de documento, título, autor, orientador e coorientador, ano, palavras-chave, assuntos, resumo, programa e universidade, link para o PDF e a URL de origem. Dados dos programas (nota CAPES, áreas, linhas de pesquisa) vêm de uma planilha complementar de PPGs.

### Limitações que você deve conhecer
- **A cobertura é desigual entre instituições.** UFRGS, UFRJ e UNISC concentram mais de 30% dos trabalhos; UEMG e UNIFESSPA têm poucos registros. Comparações entre universidades devem considerar esse peso.
- **As referências bibliográficas cobrem apenas parte do acervo.** Hoje foram extraídas de 182 dos 5.012 trabalhos, então análises de citação não representam a base inteira.
- **PDFs escaneados (imagem) ainda não têm referências extraídas**; ficam marcados para processamento futuro.
- **Os nomes de autores citados passam por deduplicação automática** e podem conter variações ainda não unificadas.
- Palavras-chave e resumos dependem do que cada repositório disponibiliza.

### Licença e como citar
- **Dataset** (`academic_data.db` e dados derivados): [CC BY 4.0](LICENSE-DATA) — livre para compartilhar e adaptar, com atribuição obrigatória.
- **Código-fonte**: [MIT](LICENSE).

> **Como citar:** *Dataset compilado por Alana Vitória Conti Deschamps, disponível em <https://github.com/alana-conti/Scraping-Base-Academica>, licenciado sob CC BY 4.0. Código licenciado sob MIT.*
> Texto legal CC BY 4.0: <https://creativecommons.org/licenses/by/4.0/legalcode>

---

## 🧭 Metodologia em linguagem simples

**Do texto aos números.** O sistema lê título, palavras-chave e resumo de cada trabalho, limpa o texto (remove palavras vazias, reduz as palavras à forma básica) e transforma cada trabalho em um vetor numérico. Trabalhos com conteúdo parecido ficam "perto" nesse espaço. Há dois métodos:

- **OpenAI IA (embeddings):** capta o *sentido* do texto; é o método usado na busca semântica.
- **TF-IDF:** conta e pondera as *palavras* do texto; é mais direto e mais fácil de interpretar.

A análise também pode usar três conjuntos de texto: **Completo** (título, palavras-chave e resumo), **Reduzido** (título e palavras-chave) e **Pares** (título e palavras-chave em pares de palavras).

**Clusters.** O algoritmo K-Means agrupa os trabalhos em 2 a 7 grupos temáticos, que podem ser vistos em projeção 3D.

**Topologia.** Mede onde cada trabalho, programa, região ou nota CAPES se posiciona em relação ao conjunto: mais central ou mais periférico (IPG, escala global), quão próximo de seus vizinhos (IPL, escala local) e o quanto cada grupo é coeso e integrado aos demais.

**Referências.** Um modelo de linguagem localiza as páginas de referências no PDF e estrutura cada citação (autor, título, ano, tipo de fonte). Os autores passam por deduplicação e, quando possível, são enriquecidos com dados do OpenAlex.

Detalhes técnicos e fórmulas:

| Tema | Documento |
| :--- | :--- |
| Topologia semântica (IPG, IPL, coesão, zonas) | [docs/analises/TOPOLOGIA_ANALISES.md](docs/analises/TOPOLOGIA_ANALISES.md) |
| Extração de referências a partir dos PDFs | [docs/pipeline/REFERENCE-EXTRACTION.md](docs/pipeline/REFERENCE-EXTRACTION.md) |
| Deduplicação de autores | [docs/pipeline/AUTHOR_DEDUPLICATION.md](docs/pipeline/AUTHOR_DEDUPLICATION.md) |

---

## 🏛 Instituições cobertas

Trabalhos coletados por universidade (25 instituições):

| Universidade | Sigla | Região | Trabalhos |
| :--- | :--- | :--- | ---: |
| Universidade Federal do Rio Grande do Sul | UFRGS | Sul | 592 |
| Universidade Federal do Rio de Janeiro | UFRJ | Sudeste | 573 |
| Universidade de Santa Cruz do Sul | UNISC | Sul | 416 |
| Universidade Estadual do Oeste do Paraná | UNIOESTE | Sul | 315 |
| Universidade Regional do Noroeste do Estado do RS | UNIJUÍ | Sul | 303 |
| Universidade Salvador | UNIFACS | Nordeste | 285 |
| Universidade Tecnológica Federal do Paraná | UTFPR | Sul | 269 |
| Universidade Regional de Blumenau | FURB | Sul | 249 |
| Universidade Candido Mendes | UCAM | Sudeste | 248 |
| Pontifícia Universidade Católica de Goiás | PUC GOIÁS | Centro-Oeste | 216 |
| Universidade Federal do Rio Grande do Norte | UFRN | Nordeste | 199 |
| Centro Universitário Alves Faria | UNIALFA | Centro-Oeste | 184 |
| Universidade Federal do Tocantins | UFT | Norte | 182 |
| Universidade de Taubaté | UNITAU | Sudeste | 166 |
| Universidade Estadual da Paraíba | UEPB | Nordeste | 157 |
| Universidade Estadual do Maranhão | UEMA | Nordeste | 118 |
| Universidade do Contestado | UNC | Sul | 109 |
| Faculdades Integradas de Taquara | FACCAT | Sul | 102 |
| Universidade Estadual de Mato Grosso do Sul | UEMS | Centro-Oeste | 72 |
| Universidade do Vale do Paraíba | UNIVAP | Sudeste | 70 |
| Universidade Federal Fluminense | UFF | Sudeste | 69 |
| Universidade Federal do Norte do Tocantins | UFNT | Norte | 56 |
| Centro Federal de Educação Tecnológica Celso Suckow da Fonseca | CEFET-RJ | Sudeste | 30 |
| Universidade Federal do Sul e Sudeste do Pará | UNIFESSPA | Norte | 20 |
| Universidade Estadual de Minas Gerais | UEMG | Sudeste | 12 |

---

## 💻 Rodar localmente

Para consultar a base, use o [site publicado](https://academic-base.guivi.tech). Rodar localmente é indicado para quem vai desenvolver, auditar ou reproduzir as análises.

**Pré-requisitos:** Docker 24+ com Compose v2 *ou* Python 3.12+ e Node.js 18+. O banco (`academic_data.db`) e os vetores (`chroma_db/`) são versionados com [Git LFS](https://git-lfs.com); rode `git lfs pull` após clonar.

```bash
cp .env.example .env     # preencha OPENAI_API_KEY, SECRET_KEY e OPENALEX_API_KEY
```

**Com Docker (recomendado):**

```bash
make dev-d               # API em http://localhost:8001 e site em http://localhost:5173
```

**Sem Docker:**

```bash
# Backend (na raiz do projeto)
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
python -m spacy download pt_core_news_lg
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8001

# Frontend (em outro terminal)
cd frontend && npm install && npm run dev
```

Docker em detalhe, variáveis de ambiente, Makefile, Nginx e deploy em produção: [docs/dev/DEPLOY.md](docs/dev/DEPLOY.md).

---

## 🛠 Para desenvolvedores

| Camada | Tecnologias |
| :--- | :--- |
| Backend | Python 3.12+, FastAPI, SQLAlchemy, Alembic, SQLite |
| PLN e análise | spaCy, NLTK, scikit-learn (TF-IDF, PCA, K-Means), OpenAI embeddings, ChromaDB |
| Frontend | React 18, Vite, Tailwind CSS, Recharts, Plotly, React Force Graph |
| Coleta | 26 scrapers em `backend/scrapers/` (um por repositório institucional) |
| Infra | Docker, Docker Compose, Nginx, Makefile |

```
/
├── backend/        # API FastAPI, scrapers, utilitários de PLN e migrações Alembic
├── frontend/       # Interface React (pages, components, services)
├── docs/           # Documentação técnica (analises/, pipeline/, dev/, WIP/)
├── docker-compose.yml
├── Makefile
└── academic_data.db   # Banco SQLite (Git LFS)
```

- Convenções de código, testes e fluxo de trabalho: [AGENTS.md](AGENTS.md)
- Testes E2E do frontend: [docs/dev/E2E_TESTS.md](docs/dev/E2E_TESTS.md)
- Execução, Docker e deploy: [docs/dev/DEPLOY.md](docs/dev/DEPLOY.md)
