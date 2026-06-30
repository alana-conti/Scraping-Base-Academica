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
│   └── requirements.txt      # Dependências Python do backend
├── frontend/                 # Interface React SPA
│   ├── src/
│   │   ├── components/       # Componentes reutilizáveis de interface
│   │   ├── contexts/         # Contexto de Autenticação (AuthContext)
│   │   ├── pages/            # Telas da aplicação (Dashboard, Analises, Vetorizacao, Biblioteca, etc.)
│   │   └── services/         # Configurações de API e Axios
│   ├── package.json          # Dependências do frontend
│   └── tailwind.config.js    # Configuração de estilos Tailwind
├── run_backend_local.bat     # Execução rápida do Backend no Windows
├── run_frontend.bat          # Execução rápida do Frontend no Windows
└── academic_data.db          # Banco de dados SQLite relacional (LFS)
```

---

## 🔑 Configuração do Ambiente

O sistema utiliza variáveis de ambiente geridas via arquivo `.env`. Para configurar:

1. Duplique o arquivo `.env.example` na raiz do projeto e renomeie-o para `.env`:
   ```bash
   cp .env.example .env
   ```
2. Edite os parâmetros no `.env` de acordo com o seu ambiente de desenvolvimento:
   ```ini
   # Conectividade e Geração de Vetores da OpenAI
   OPENAI_API_KEY=sua_chave_real_aqui
   OPENAI_MODEL=text-embedding-3-large

   # Parâmetros de Criptografia JWT
   SECRET_KEY=sua_chave_secreta_criptografica_aqui
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=480
   ```

---

## 🚀 Como Executar o Projeto

### Pré-requisitos
*   **Python 3.12+**
*   **Node.js 18+**

### 1. Inicialização do Backend
O backend utiliza um ambiente virtual Python para gerenciamento isolado de dependências.

```bash
cd backend

# Criar o ambiente virtual (venv)
python -m venv .venv

# Ativar o ambiente
# No Windows (PowerShell):
.venv\Scripts\Activate.ps1
# No Windows (CMD):
.venv\Scripts\activate.bat
# No Linux/Mac:
source .venv/bin/activate

# Instalar as dependências necessárias
pip install -r requirements.txt

# Baixar o modelo linguístico do spaCy
python -m spacy download pt_core_news_sm
```

Após configurado, você pode iniciar o servidor FastAPI diretamente via script da raiz do projeto:
```bash
# Executar a partir da raiz do repositório no Windows
.\run_backend_local.bat
```
O servidor ficará disponível por padrão em `http://localhost:8000`.

### 2. Inicialização do Frontend
Navegue para o diretório `/frontend`, instale as dependências e inicie o servidor de desenvolvimento.

```bash
cd frontend

# Instalar as dependências do npm
npm install
```

Após a instalação, você pode iniciar o servidor de desenvolvimento Vite a partir da raiz do repositório:
```bash
# Executar a partir da raiz do repositório no Windows
.\run_frontend.bat
```
A interface ficará disponível por padrão em `http://localhost:5173`.

---

## 📊 Módulos da Interface Visual

A aplicação web é subdividida em telas funcionais projetadas para diferentes perfis e análises:

1.  **Dashboard**: Consolida estatísticas quantitativas gerais do banco, como total de registros, distribuição regional das pesquisas, notas CAPES representativas e gráficos históricos.
2.  **Biblioteca Digital & Busca Semântica**: Exibição tabular paginada de todos os registros. Inclui pesquisa por palavras-chave tradicionais ou **busca vetorial cognitiva** (utilizando IA com relevância de similaridade de cosseno de corte `>= 0.35`). Permite o download direto de PDFs locais integrados.
3.  **Vetorização & NLP**: Painel interativo de processamento de texto. Exibe a cadeia de PLN (texto original, tokens gerados, stopwords removidas e lematização spaCy) e a renderização 3D dinâmica do espaço semântico das pesquisas por meio do Plotly.
4.  **Análises (Clusters & Semântica)**: Modelagem de clusterização (K-Means) de 2 a 7 grupos. Exibe o grafo interativo inter-cluster de forças (centróides de PPGs) e a coesão semântica interna de cada programa acadêmico.
5.  **Acessos & Favoritos**: Métricas detalhadas de acessos por publicação, termos mais procurados no sistema, cesta de análise customizada e área pessoal de artigos salvos (favoritos) por usuário.
6.  **Controle Administrativo**: Interface exclusiva para perfil `admin` para gerenciamento completo dos usuários (criação, edição e exclusão com tratamento de deleção em cascata) e controle de jobs assíncronos em lote para indexação vetorial.
