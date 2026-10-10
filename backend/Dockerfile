# Backend - FastAPI + SQLAlchemy + spaCy
# Build context: raiz do projeto (.)
# docker build -f backend/Dockerfile -t scraping-backend .
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Deps de sistema: build-essential para compilar numpy/scipy/sklearn se precisar,
# curl para healthcheck. Sem playwright/browsers (imagem ~900MB vs 2.1GB).
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Instala dependências Python primeiro (cache de layer)
COPY backend/requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

# Modelo spaCy usado em backend/utils/nlp_processor.py (default pt_core_news_lg)
# Fallback para sm se lg falhar (rede/modelo indisponível)
RUN python -m spacy download pt_core_news_lg || python -m spacy download pt_core_news_sm

# Copia código do backend
COPY backend ./backend

# Diretório para dados auxiliares (se usar DATABASE_URL com /app/data)
RUN mkdir -p /app/data

# Nota: academic_data.db (~114 MB; vetores densos em ./chroma_db, ~575 MB) NÃO é copiado para manter imagem leve.
# Ele é fornecido via bind mount ./academic_data.db:/app/academic_data.db
# Se rodar sem compose, o app cria um DB vazio via Base.metadata.create_all.
# Para incluir seed no build, descomente:
# COPY academic_data.db ./academic_data.db

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:8000/ || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
