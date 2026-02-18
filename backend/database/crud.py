from sqlalchemy.orm import Session, joinedload
from . import models

# ... (lines 4-41 unchanged)

def get_publications(db: Session, skip: int = 0, limit: int = 100, type_filter: str = None, sort_by: str = 'id', order: str = 'asc'):
    query = db.query(models.Publication).options(joinedload(models.Publication.ppg))
    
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
