from sqlalchemy.orm import Session, joinedload
from . import models

def get_or_create_university(db: Session, name: str, region: str = None):
    uni = db.query(models.University).filter(models.University.name == name).first()
    if not uni:
        uni = models.University(name=name, region=region)
        db.add(uni)
        db.commit()
        db.refresh(uni)
    return uni

def get_or_create_ppg(db: Session, name: str, university_id: int):
    ppg = db.query(models.PPG).filter(
        models.PPG.nome_programa == name,
        models.PPG.university_id == university_id
    ).first()
    if not ppg:
        ppg = models.PPG(nome_programa=name, university_id=university_id)
        db.add(ppg)
        db.commit()
        db.refresh(ppg)
    return ppg

def create_publication(db: Session, publication_data: dict, ppg_id: int):
    # Check if exists by source_url to avoid duplicates
    existing = db.query(models.Publication).filter(models.Publication.fonte_url == publication_data['fonte_url']).first()
    if existing:
        # Update existing fields (specifically those that might be new/changed)
        existing.titulo = publication_data.get('titulo', existing.titulo)
        existing.link_pdf = publication_data.get('link_pdf', existing.link_pdf)
        existing.resumo = publication_data.get('resumo', existing.resumo)
        existing.palavras_chave = publication_data.get('palavras_chave', existing.palavras_chave)
        existing.referencia = publication_data.get('referencia', existing.referencia)
        existing.coorientador = publication_data.get('coorientador', existing.coorientador)
        existing.orientador = publication_data.get('orientador', existing.orientador)
        
        if publication_data.get('ano'):
            existing.ano = publication_data.get('ano')
            
        db.commit()
        db.refresh(existing)
        return existing
    
    db_pub = models.Publication(**publication_data, ppg_id=ppg_id)
    db.add(db_pub)
    db.commit()
    db.refresh(db_pub)
    return db_pub

def get_publications(db: Session, skip: int = 0, limit: int = 100, type_filter: str = None, sort_by: str = 'id', order: str = 'asc'):
    query = db.query(models.Publication).options(
        joinedload(models.Publication.ppg).joinedload(models.PPG.university)
    )
    
    if type_filter and type_filter != 'all':
        query = query.filter(models.Publication.tipo_documento == type_filter)
        
    total = query.count()
    
    # Sorting logic
    sort_column = getattr(models.Publication, sort_by, models.Publication.id)
    if order == 'desc':
        query = query.order_by(sort_column.desc())
    else:
        query = query.order_by(sort_column.asc())
        
    data = query.offset(skip).limit(limit).all()
    
    return {"data": data, "total": total}

def get_all_source_urls(db: Session):
    return [r.fonte_url for r in db.query(models.Publication.fonte_url).all()]

def get_completed_source_urls(db: Session):
    # Returns URLs that have the 'referencia' field populated (not null)
    return [r.fonte_url for r in db.query(models.Publication.fonte_url).filter(models.Publication.referencia.isnot(None)).all()]

def get_publication_stats(db: Session):
    total = db.query(models.Publication).count()
    teses = db.query(models.Publication).filter(models.Publication.tipo_documento == 'Tese').count()
    dissertacoes = db.query(models.Publication).filter(models.Publication.tipo_documento == 'Dissertação').count()
    return {
        "total": total,
        "teses": teses,
        "dissertacoes": dissertacoes
    }

def delete_publication(db: Session, publication_id: int):
    pub = db.query(models.Publication).filter(models.Publication.id == publication_id).first()
    if pub:
        db.delete(pub)
        db.commit()
        return True
    return False
