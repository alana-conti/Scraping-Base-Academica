from sqlalchemy import Column, Integer, Float, String, Text, DateTime, ForeignKey, Table, UniqueConstraint, CheckConstraint, Index
from sqlalchemy.orm import relationship, declarative_base, validates
from datetime import datetime

Base = declarative_base()

publication_cited_references = Table(
    "publication_cited_references",
    Base.metadata,
    Column("publication_id", Integer, ForeignKey("publications.id"), primary_key=True),
    Column(
        "cited_reference_id",
        Integer,
        ForeignKey("cited_references.id"),
        primary_key=True,
    ),
)

cited_reference_authors = Table(
    "cited_reference_authors",
    Base.metadata,
    Column(
        "cited_reference_id",
        Integer,
        ForeignKey("cited_references.id"),
        primary_key=True,
    ),
    Column(
        "canonical_author_id",
        Integer,
        ForeignKey("canonical_authors.id"),
        primary_key=True,
    ),
    Column("ordem", Integer, nullable=True),
    Column("validation_need", Integer, nullable=False, default=0),  # 0=aprovado, 1=pendente
)


class University(Base):
    __tablename__ = "universities"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, unique=True, nullable=False)
    acronym = Column(String, nullable=True)
    region = Column(String, nullable=True)

    # Relacionamento 1:N com PPG
    ppgs = relationship("PPG", back_populates="university")


class PPG(Base):
    __tablename__ = "ppgs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome_programa = Column(String, nullable=False)
    sigla = Column(String, nullable=True)
    nota_capes = Column(String, nullable=True)
    ano_criacao = Column(Integer, nullable=True)
    oferta = Column(String, nullable=True)
    area_concentracao = Column(String, nullable=True)
    linhas_pesquisa = Column(Text, nullable=True)
    nota_2021_2024 = Column(String, nullable=True)
    nota_2025_2028 = Column(String, nullable=True)

    university_id = Column(Integer, ForeignKey("universities.id"), nullable=False)

    # Relacionamento N:1 com University
    university = relationship("University", back_populates="ppgs")

    # Relacionamento 1:N com Publication (uma publicação pertence a um PPG)
    publications = relationship("Publication", back_populates="ppg")


class Publication(Base):
    __tablename__ = "publications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # Colunas solicitadas (mapeamento)
    tipo_documento = Column(String, nullable=True)  # Tipo_documento
    autor = Column(String, nullable=True)  # Autor
    titulo = Column(String, nullable=False)  # Título
    orientador = Column(String, nullable=True)  # Orientador
    coorientador = Column(String, nullable=True, default="N/A")  # Coorientador
    referencia = Column(Text, nullable=True)  # Referência (Citation)
    assuntos = Column(String, nullable=True)  # Assuntos
    autores_secundarios = Column(String, nullable=True)  # Autores_Secundarios
    link_pdf = Column(String, nullable=True)  # Link_PDF
    palavras_chave = Column(String, nullable=True)  # Palavras-chave
    fonte_url = Column(String, nullable=False)  # Fonte_URL
    ano = Column(Integer, nullable=True)  # Ano
    caminho_local = Column(String, nullable=True)  # Caminho_Local
    resumo = Column("resumo_llm", Text, nullable=True)  # Resumo_LLM

    # Internal usage
    ppg_id = Column(Integer, ForeignKey("ppgs.id"))
    scraped_at = Column(DateTime, default=datetime.utcnow)

    # Reference extraction pipeline
    status = Column(
        String, nullable=False, default="REFERENCES_IDENTIFICATION"
    )  # REFERENCES_IDENTIFICATION | REFERENCES_PARSING | REFERENCES_COMPLETED
    pagina_inicio_ref = Column(Integer, nullable=True)
    pagina_fim_ref = Column(Integer, nullable=True)

    ppg = relationship("PPG", back_populates="publications")
    embedding = relationship(
        "PublicationEmbedding", back_populates="publication", uselist=False
    )
    embedding_reduzido = relationship(
        "PublicationEmbeddingReduzido", back_populates="publication", uselist=False
    )
    cited_references = relationship(
        "CitedReference", back_populates="publication", cascade="all, delete-orphan"
    )
    cited_references_shared = relationship(
        "CitedReference",
        secondary=publication_cited_references,
        back_populates="publications",
    )


class PublicationEmbedding(Base):
    __tablename__ = "publication_embeddings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    publication_id = Column(
        Integer, ForeignKey("publications.id"), nullable=False, unique=True
    )

    # Dados textuais e processamento
    texto_concatenado = Column(
        Text, nullable=False
    )  # 'título' + '.' + 'palavras-chave' + '.' + 'resumo'
    tokenizacao = Column(Text, nullable=True)
    stopwords_simbolos = Column(Text, nullable=True)  # Limpeza de stopwords e símbolos
    lematizacao = Column(Text, nullable=True)  # Redução à forma de dicionário

    # Embeddings e Similaridade (vetores densos vivem no ChromaDB — ver backend/vectorstore)
    similaridade_cos_tf_idf = Column(
        Text, nullable=True
    )  # Similaridade de cosseno (Relevância)
    coordenadas_tf_idf = Column(Text, nullable=True)  # Coordenadas 3D (X, Y, Z) via PCA
    similaridade_cos_embeddings_ia = Column(
        Text, nullable=True
    )  # Similaridade de cosseno via IA
    coordenadas_embeddings_ia = Column(Text, nullable=True)  # Coordenadas 3D via IA

    # Relacionamento
    publication = relationship("Publication", back_populates="embedding")


class PublicationEmbeddingReduzido(Base):
    __tablename__ = "publication_embeddings_reduzido"

    id = Column(Integer, primary_key=True, autoincrement=True)
    publication_id = Column(
        Integer, ForeignKey("publications.id"), nullable=False, unique=True
    )

    # Dados textuais e processamento
    texto_concatenado = Column(
        Text, nullable=False
    )  # 'título' + '.' + 'palavras-chave' + '.' + 'resumo'
    texto_concatenado_simples = Column(
        Text, nullable=True
    )  # 'título' + '.' + 'palavras-chave'
    tokenizacao = Column(Text, nullable=True)
    stopwords_simbolos = Column(Text, nullable=True)  # Limpeza de stopwords e símbolos
    lematizacao = Column(Text, nullable=True)  # Redução à forma de dicionário

    # Embeddings e Similaridade (vetores densos vivem no ChromaDB — ver backend/vectorstore)
    # Mantidos no SQLite: similaridades e coordenadas 3D (leves, usadas em listagens).
    similaridade_cos_tf_idf = Column(
        Text, nullable=True
    )  # Similaridade de cosseno (Relevância)
    coordenadas_tf_idf = Column(Text, nullable=True)  # Coordenadas 3D (X, Y, Z) via PCA

    # Suporte a 2-grams (bi-gramas) — leves, mantidos no SQLite
    similaridade_cos_tf_idf_2gram = Column(Text, nullable=True)
    coordenadas_tf_idf_2gram = Column(Text, nullable=True)

    similaridade_cos_embeddings_ia = Column(
        Text, nullable=True
    )  # Similaridade de cosseno via IA
    coordenadas_embeddings_ia = Column(Text, nullable=True)  # Coordenadas 3D via IA

    # Relacionamento
    publication = relationship("Publication", back_populates="embedding_reduzido")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, unique=True, nullable=False)
    email = Column(String, unique=True, nullable=True)  # Added for separate email
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False, default="leitor")  # "admin" or "leitor"

    # Perfil Expandido
    faixa_etaria = Column(String, nullable=True)
    ocupacao = Column(String, nullable=False)  # estudante, pesquisador, bolsista, etc.
    nivel_escolaridade = Column(String, nullable=False)
    universidade = Column(String, nullable=True)
    programa_pos_graduacao = Column(String, nullable=True)

    # Metricas de Acesso
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)

    # Password Recovery
    reset_code = Column(String, nullable=True)
    reset_code_expires = Column(DateTime, nullable=True)


class SavedPublication(Base):
    __tablename__ = "saved_publications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    publication_id = Column(Integer, ForeignKey("publications.id"), nullable=False)
    saved_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
    publication = relationship("Publication")


class SavedAnalysis(Base):
    __tablename__ = "saved_analyses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String, nullable=False)
    basket_ids = Column(Text, nullable=False)  # JSON list of publication IDs
    saved_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")


class SearchLog(Base):
    __tablename__ = "search_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    query = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    mode = Column(String, nullable=True)  # "keyword" | "semantic"
    result_count = Column(Integer, nullable=True)
    filters = Column(Text, nullable=True)  # JSON dos filtros ativos

    user = relationship("User")


class AccessLog(Base):
    __tablename__ = "access_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    publication_id = Column(Integer, ForeignKey("publications.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
    publication = relationship("Publication")


class AnalysisLog(Base):
    __tablename__ = "analysis_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    publication_id = Column(Integer, ForeignKey("publications.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
    publication = relationship("Publication")


class UsageEvent(Base):
    """Evento de uso (com ou sem login). session_id é aleatório por aba (sessionStorage),
    não persiste entre visitas e não identifica a pessoa."""

    __tablename__ = "usage_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event = Column(String(40), nullable=False, index=True)
    session_id = Column(String(64), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    props = Column(Text, nullable=True)  # JSON pequeno (aspecto, motor, modo...)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


class CitedReference(Base):
    __tablename__ = "cited_references"

    id = Column(Integer, primary_key=True, autoincrement=True)
    publication_id = Column(Integer, ForeignKey("publications.id"), nullable=True)
    raw_text = Column(Text, nullable=False)  # Texto bruto na íntegra
    raw_text_hash = Column(String(64), nullable=True, index=True)
    parsed_title = Column(String, nullable=True)
    parsed_year = Column(Integer, nullable=True)
    publication_type = Column(String, nullable=True)
    university = Column(String, nullable=True)

    publication = relationship("Publication", back_populates="cited_references")
    publications = relationship(
        "Publication",
        secondary=publication_cited_references,
        back_populates="cited_references_shared",
    )
    authors = relationship(
        "CanonicalAuthor",
        secondary=cited_reference_authors,
        back_populates="references",
        order_by="cited_reference_authors.c.ordem",
    )


class CanonicalAuthor(Base):
    __tablename__ = "canonical_authors"

    id = Column(Integer, primary_key=True, autoincrement=True)
    canonical_name = Column(String, unique=True, nullable=False)  # ex: CONTI, Alana
    # Vínculo externo auditável com OpenAlex (preenchido só após curadoria HIGH)
    # UNIQUE com NULL permitido em SQLite: múltiplos NULL ok, mas um openalex_id não repete.
    openalex_author_id = Column(String, nullable=True, unique=True, index=True)

    references = relationship(
        "CitedReference",
        secondary=cited_reference_authors,
        back_populates="authors",
    )
    aliases = relationship(
        "AuthorAlias", back_populates="canonical_author", cascade="all, delete-orphan"
    )


class AuthorAlias(Base):
    __tablename__ = "author_aliases"
    __table_args__ = (
        UniqueConstraint("alias_name", name="uq_author_alias_alias_name"),
        # Backstop no banco: sem espacos nas bordas. Case e acentos sao
        # normalizados em Python (@validates: str.upper e Unicode-aware, o
        # UPPER() do SQLite so dobra ASCII).
        CheckConstraint("alias_name = TRIM(alias_name)", name="ck_author_alias_no_edge_space"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    canonical_author_id = Column(
        Integer, ForeignKey("canonical_authors.id"), nullable=False
    )
    alias_name = Column(String, nullable=False)  # ex: CONTI, A. C. (sempre UPPER sem espacos nas bordas)

    canonical_author = relationship("CanonicalAuthor", back_populates="aliases")

    @validates("alias_name")
    def _normalize_alias_name(self, key, value):
        # Normaliza em Python (Unicode-aware: .upper() dobra acentos, ao
        # contrario do UPPER() do SQLite que so cobre ASCII). Garante que a
        # UNIQUE global em alias_name valha para grafias variadas na escrita.
        return value.strip().upper()


class ReferenceExtractionLog(Base):
    __tablename__ = "reference_extraction_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    publication_id = Column(
        Integer, ForeignKey("publications.id"), nullable=False, unique=True
    )
    status = Column(
        String, nullable=False
    )  # SUCCESS | FAILED_NO_HEADER | FAILED_OCR_EMPTY | FAILED_PARSING | FAILED_VISION_EMPTY | PENDING_VISION_FALLBACK
    error_message = Column(Text, nullable=True)
    executed_at = Column(DateTime, default=datetime.utcnow)

    publication = relationship("Publication")


class BatchJob(Base):
    __tablename__ = "batch_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    openai_batch_id = Column(String, nullable=True)
    job_type = Column(
        String, nullable=False
    )  # embeddings | page_detection | citation_parsing | vision_fallback
    status = Column(
        String, nullable=False, default="pending"
    )  # pending | in_progress | completed | collecting | collected | failed | expired | cancelled
    model_used = Column(String, nullable=True)
    request_count_total = Column(Integer, default=0)
    request_count_completed = Column(Integer, default=0)
    request_count_failed = Column(Integer, default=0)
    batch_file_path = Column(String, nullable=True)
    submitted_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)


class TopologyAnalysisRun(Base):
    __tablename__ = "topology_analysis_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    engine = Column(String, nullable=False)  # "ai" | "tfidf"
    dataset = Column(String, nullable=False)  # "completo" | "reduzido" | "pares"
    k_neighbors = Column(Integer, nullable=False, default=10)
    balance_by = Column(String, nullable=True)  # "none" | "ppg" | "regiao" | "nota"
    threshold_method = Column(String, nullable=True)  # "mean" | "median" (proveniência do run)
    created_at = Column(DateTime, default=datetime.utcnow)
    # Centroide global do run (JSON array de floats) — permite fallback de IPG
    # para pubs novas sem recomputar o pipeline full-dataset.
    global_centroid = Column(Text, nullable=True)
    embedding_count = Column(Integer, nullable=True)  # N de vetores do run
    p20_ipg = Column(Float, nullable=True)  # thresholds de zona sobre o IPG bruto
    p80_ipg = Column(Float, nullable=True)

    cache_entries = relationship(
        "PublicationTopologyCache",
        back_populates="run",
        cascade="all, delete-orphan",
    )


class PublicationTopologyCache(Base):
    __tablename__ = "publication_topology_cache"
    __table_args__ = (
        UniqueConstraint("run_id", "publication_id", name="uq_cache_run_publication"),
        Index("ix_cache_publication_id", "publication_id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(Integer, ForeignKey("topology_analysis_runs.id"), nullable=False)
    publication_id = Column(
        Integer, ForeignKey("publications.id"), nullable=False
    )
    centralidade_global = Column(Float, nullable=False)
    centralidade_percentil = Column(Float, nullable=False)
    densidade_local = Column(Float, nullable=False)
    integracao = Column(Float, nullable=False)
    homofilia = Column(Float, nullable=False)
    tipologia_quadrante = Column(String, nullable=False)

    run = relationship("TopologyAnalysisRun", back_populates="cache_entries")
    publication = relationship("Publication")


# --- OpenAlex cache (Etapa 2.x) ---


class OpenAlexWorkCache(Base):
    """Cache por obra (query titulo+ano -> Work). TTL 30d."""

    __tablename__ = "openalex_work_cache"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # Referência âncora quando a busca partiu de uma CitedReference; NULL se busca avulsa
    cited_reference_id = Column(Integer, ForeignKey("cited_references.id"), nullable=True, index=True)
    query_title = Column(String, nullable=False)
    query_year = Column(Integer, nullable=True)
    # Campos do Work retornado (quando há match HIGH)
    openalex_id = Column(String, nullable=True, index=True)  # https://openalex.org/W...
    display_name = Column(String, nullable=True)
    publication_year = Column(Integer, nullable=True)
    authorships_json = Column(Text, nullable=True)  # JSON list de authorships
    match_score = Column(Float, nullable=True)  # 1.0 = normalize_title exato
    confidence = Column(String, nullable=True)  # HIGH / MEDIUM / LOW / NO_MATCH
    fetched_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=True, index=True)

    cited_reference = relationship("CitedReference")


class OpenAlexAuthorCache(Base):
    """Cache por autor (author.id -> lista de obras). TTL 30d, reaproveitado por expansão.

    Armazena o payload de works do autor para evitar re-buscar todas as obras
    quando novas CitedReference do mesmo autor surgirem.
    """

    __tablename__ = "openalex_author_cache"

    id = Column(Integer, primary_key=True, autoincrement=True)
    openalex_author_id = Column(String, nullable=False, unique=True, index=True)  # https://openalex.org/A...
    display_name = Column(String, nullable=True)
    orcid = Column(String, nullable=True)
    works_json = Column(Text, nullable=True)  # JSON list de {openalex_id, display_name, publication_year, authorships}
    works_count = Column(Integer, nullable=True)
    fetched_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=True, index=True)

