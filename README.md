# Scraping Teses e Dissertações

Este projeto é uma ferramenta para coleta, armazenamento e visualização de dados acadêmicos (teses e dissertações). O sistema realiza web scraping de repositórios institucionais (atualmente focado na FURB), armazena metadados e arquivos PDF, e oferece uma interface web para consulta e exportação dos dados.

## 🏗 Arquitetura do Projeto

O projeto é dividido em duas partes principais: Backend (API e Scrapers) e Frontend (Interface do Usuário).

### 🔙 Backend (`/backend`)

O backend é construído em **Python** utilizando o framework **FastAPI**. Ele é responsável por gerenciar a lógica de negócios, executar os scrapers em segundo plano e servir os dados via API REST.

**Tecnologias utilizadas:**
*   **FastAPI:** Framework web moderno e rápido para construção de APIs.
*   **SQLAlchemy:** ORM para interação com o banco de dados.
*   **SQLite:** Banco de dados relacional (arquivo `academic_data.db`).
*   **Pandas:** Manipulação de dados e exportação (CSV/Excel).
*   **BeautifulSoup / Requests:** Bibliotecas para realização do web scraping.
*   **Background Tasks:** Gerenciamento de tarefas assíncronas (ex: scraping).

**Principais funcionalidades:**
*   Endpoint para iniciar o scraping da FURB (`POST /scrape/furb`).
*   Listagem paginada de publicações (`GET /publications/`).
*   Exportação de dados para CSV e Excel.
*   Download e armazenamento local de PDFs.
*   Integração para geração de resumos via LLM.

### 🖥 Frontend (`/frontend`)

O frontend é uma Single Page Application (SPA) construída com **React**.

**Tecnologias utilizadas:**
*   **React:** Biblioteca JavaScript para construção de interfaces.
*   **Vite:** Ferramenta de build e servidor de desenvolvimento rápido.
*   **Tailwind CSS:** Framework utilitário para estilização.
*   **React Router DOM:** Gerenciamento de rotas.
*   **Axios:** Cliente HTTP para comunicação com o backend.

**Principais funcionalidades:**
*   Visualização tabular dos dados coletados.
*   Botões para acionar o scraping e exportar relatórios.
*   Interface responsiva e amigável.

## 🚀 Como Executar

### Pré-requisitos
*   Python 3.8+
*   Node.js 16+

```markdown
### Configuração do Backend

1.  Navegue até a pasta `backend`:
    ```bash
    cd backend
    ```
2.  Crie e ative um ambiente virtual:
    ```bash
    python -m venv venv
    # Windows
    venv\Scripts\activate
    # Linux/Mac
    source venv/bin/activate
    ```
3.  Instale as dependências a partir do arquivo `requirements.txt`:
    ```bash
    pip install -r requirements.txt
    ```
4.  Execute o servidor utilizando o script:
    ```bash
    python -m uvicorn backend.main:app --reload
    ```

### Configuração do Frontend

1.  Navegue até a pasta `frontend`:
    ```bash
    cd frontend
    ```
2.  Instale as dependências:
    ```bash
    npm install
    ```
3.  Execute o projeto utilizando o script:
    ```bash
    run_frontend.bat
    ```
```

## 📂 Estrutura de Pastas

```
/
├── backend/            # Código fonte do servidor Python
│   ├── database/       # Modelos e conexão com BD
│   ├── scrapers/       # Scripts de coleta de dados
│   ├── main.py         # Ponto de entrada da API
│   └── ...
├── frontend/           # Código fonte da interface React
│   ├── src/            # Componentes, serviços e páginas
│   ├── public/         # Assets estáticos
│   └── ...
├── downloads_pdfs/     # PDFs baixados pelos scrapers (gerado automaticamente)
└── academic_data.db    # Banco de dados SQLite (gerado automaticamente)
```
