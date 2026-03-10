from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Table
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime

Base = declarative_base()

# Removed association table as relationship is now 1:N (University -> PPG)

class University(Base):
    __tablename__ = 'universities'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, unique=True, nullable=False)
    acronym = Column(String, nullable=True)
    region = Column(String, nullable=True)
    
    # Relacionamento 1:N com PPG
    ppgs = relationship("PPG", back_populates="university")

class PPG(Base):
    __tablename__ = 'ppgs'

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
    
    university_id = Column(Integer, ForeignKey('universities.id'), nullable=False)
    
    # Relacionamento N:1 com University
    university = relationship("University", back_populates="ppgs")
    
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
    palavras_chave = Column(String, nullable=True) # Palavras-chave
    fonte_url = Column(String, unique=True, nullable=False) # Fonte_URL
    ano = Column(Integer, nullable=True) # Ano
    caminho_local = Column(String, nullable=True) # Caminho_Local
    resumo = Column("resumo_llm", Text, nullable=True) # Resumo_LLM
    
    # Internal usage
    ppg_id = Column(Integer, ForeignKey('ppgs.id'))
    scraped_at = Column(DateTime, default=datetime.utcnow)

    ppg = relationship("PPG", back_populates="publications")
