from sqlalchemy.orm import Session
from . import models

def get_or_create_university(db: Session, name: str, region: str = None):
    uni = db.query(models.University).filter(models.University.name == name).first()
    if not uni:
        uni = models.University(name=name, region=region)
        db.add(uni)
        db.commit()
        db.refresh(uni)
    return uni

def get_or_create_ppg(db: Session, name: str):
    ppg = db.query(models.PPG).filter(models.PPG.nome == name).first()
    if not ppg:
        ppg = models.PPG(nome=name)
        db.add(ppg)
        db.commit()
        db.refresh(ppg)
    return ppg

def create_publication(db: Session, publication_data: dict, ppg_id: int):
    # Check if exists by source_url to avoid duplicates
    existing = db.query(models.Publication).filter(models.Publication.fonte_url == publication_data['fonte_url']).first()
    if existing:
        return existing
    
    db_pub = models.Publication(**publication_data, ppg_id=ppg_id)
    db.add(db_pub)
    db.commit()
    db.refresh(db_pub)
    return db_pub

def get_publications(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Publication).offset(skip).limit(limit).all()

def get_all_source_urls(db: Session):
    return [r.fonte_url for r in db.query(models.Publication.fonte_url).all()]
