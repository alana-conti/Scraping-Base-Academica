from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Table
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime

Base = declarative_base()

# Tabela de associação N:N entre University e PPG
university_ppg = Table(
    'university_ppg',
    Base.metadata,
    Column('university_id', Integer, ForeignKey('universities.id'), primary_key=True),
    Column('ppg_id', Integer, ForeignKey('ppgs.id'), primary_key=True)
)

class University(Base):
    __tablename__ = 'universities'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, unique=True, nullable=False)
    acronym = Column(String, nullable=True)
    region = Column(String, nullable=True)
    
    # Relacionamento N:N com PPG
    ppgs = relationship("PPG", secondary=university_ppg, back_populates="universities")

class PPG(Base):
    __tablename__ = 'ppgs'

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome_programa = Column(String, unique=True, nullable=False)
    
    # Relacionamento N:N com University
    universities = relationship("University", secondary=university_ppg, back_populates="ppgs")
    
    # Relacionamento 1:N com Publication (uma publicação pertence a um PPG)
    publications = relationship("Publication", back_populates="ppg")

class Publication(Base):
    __tablename__ = 'publications'

    id = Column(Integer, primary_key=True, autoincrement=True)
    # Colunas solicitadas (mapeamento)
    tipo_documento = Column(String, nullable=True) # Tipo_documento
    autor = Column(String, nullable=True) # Autor
    titulo = Column(String, nullable=False) # Título
    orientador = Column(String, nullable=True) # Orientador
    coorientador = Column(String, nullable=True, default='N/A') # Coorientador
    referencia = Column(Text, nullable=True) # Referência (Citation)
    assuntos = Column(String, nullable=True) # Assuntos
    autores_secundarios = Column(String, nullable=True) # Autores_Secundarios
    link_pdf = Column(String, nullable=True) # Link_PDF
    fonte_url = Column(String, unique=True, nullable=False) # Fonte_URL
    ano = Column(Integer, nullable=True) # Ano
    caminho_local = Column(String, nullable=True) # Caminho_Local
    resumo_llm = Column(Text, nullable=True) # Resumo_LLM
    
    # Internal usage
    ppg_id = Column(Integer, ForeignKey('ppgs.id'))
    scraped_at = Column(DateTime, default=datetime.utcnow)

    ppg = relationship("PPG", back_populates="publications")
