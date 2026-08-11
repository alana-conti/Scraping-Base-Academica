from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime

class PublicationDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    tipo_documento: Optional[str] = None
    autor: Optional[str] = None
    titulo: str
    orientador: Optional[str] = None
    coorientador: Optional[str] = "N/A"
    referencia: Optional[str] = None
    assuntos: Optional[str] = None
    autores_secundarios: Optional[str] = None
    link_pdf: Optional[str] = None
    palavras_chave: Optional[str] = None
    fonte_url: str
    ano: Optional[int] = None
    caminho_local: Optional[str] = None
    resumo: Optional[str] = None
    scraped_at: Optional[datetime] = None
    
    # Novos campos solicitados
    universidade: Optional[str] = None
    ppg: Optional[str] = None
    sigla: Optional[str] = None
    ipg: Optional[float] = None
    status: Optional[str] = "REFERENCES_IDENTIFICATION"
