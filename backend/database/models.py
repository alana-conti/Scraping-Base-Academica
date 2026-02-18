from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime

Base = declarative_base()

class University(Base):
    __tablename__ = 'universities'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, unique=True, nullable=False)
    acronym = Column(String, nullable=True)
    region = Column(String, nullable=True)
    
    publications = relationship("Publication", back_populates="university")

class Publication(Base):
    __tablename__ = 'publications'

    id = Column(Integer, primary_key=True, autoincrement=True)
    # Colunas solicitadas (mapeamento)
    tipo_documento = Column(String, nullable=True) # Tipo_documento
    autor = Column(String, nullable=True) # Autor
    titulo = Column(String, nullable=False) # Título
    orientador = Column(String, nullable=True) # Orientador
    assuntos = Column(String, nullable=True) # Assuntos
    autores_secundarios = Column(String, nullable=True) # Autores_Secundarios
    link_pdf = Column(String, nullable=True) # Link_PDF
    fonte_url = Column(String, unique=True, nullable=False) # Fonte_URL
    ano = Column(Integer, nullable=True) # Ano
    caminho_local = Column(String, nullable=True) # Caminho_Local
    resumo_llm = Column(Text, nullable=True) # Resumo_LLM
    
    # Internal usage
    university_id = Column(Integer, ForeignKey('universities.id'))
    scraped_at = Column(DateTime, default=datetime.utcnow)

    university = relationship("University", back_populates="publications")
