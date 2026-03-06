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

def get_publications(db: Session, skip: int = 0, limit: int = 100, type_filter: str = None, sort_by: str = 'id', order: str = 'asc', filters: dict = None):
    query = db.query(models.Publication).options(
        joinedload(models.Publication.ppg).joinedload(models.PPG.university)
    )
    
    if type_filter and type_filter != 'all':
        query = query.filter(models.Publication.tipo_documento == type_filter)
    
    # Apply filters
    if filters:
        # Universidade filter - requires join with PPG and University
        if filters.get('universidade'):
            query = query.join(models.Publication.ppg).join(models.PPG.university)
            query = query.filter(models.University.name.ilike(f"%{filters['universidade']}%"))
        
        # Text filters using ilike (case-insensitive contains)
        if filters.get('titulo'):
            query = query.filter(models.Publication.titulo.ilike(f"%{filters['titulo']}%"))
        
        if filters.get('autor'):
            query = query.filter(models.Publication.autor.ilike(f"%{filters['autor']}%"))
        
        if filters.get('orientador'):
            query = query.filter(models.Publication.orientador.ilike(f"%{filters['orientador']}%"))
        
        if filters.get('palavras_chave'):
            query = query.filter(models.Publication.palavras_chave.ilike(f"%{filters['palavras_chave']}%"))
        
        if filters.get('ano'):
            query = query.filter(models.Publication.ano == filters['ano'])
        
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

def get_analytics_ppg_types(db: Session):
    from sqlalchemy import func
    # Group by PPG name and document type
    results = db.query(
        models.University.name,
        models.PPG.nome_programa,
        models.PPG.sigla,
        models.Publication.tipo_documento,
        func.count(models.Publication.id).label('count')
    ).join(models.Publication, models.PPG.id == models.Publication.ppg_id)\
     .join(models.University, models.PPG.university_id == models.University.id)\
     .group_by(models.University.name, models.PPG.nome_programa, models.PPG.sigla, models.Publication.tipo_documento).all()
    
    # Format into dict: {(uni_name, ppg_name): {"Mestrado": X, "Doutorado": Y, "Universidade": Z, "PPG": ppg_name, "Sigla": sigla}}
    data = {}
    for uni_name, ppg_name, sigla, tipo, count in results:
        key = (uni_name, ppg_name)
        if key not in data:
            label = f"{uni_name}/{sigla}" if sigla else uni_name
            data[key] = {"Mestrado": 0, "Doutorado": 0, "Universidade": uni_name, "PPG": ppg_name, "label": label}
        
        # Normalize types
        t = (tipo or "").lower()
        if "disserta" in t or "mestrado" in t:
            data[key]["Mestrado"] += count
        elif "tese" in t or "doutorado" in t:
            data[key]["Doutorado"] += count
            
    # Convert to list format
    return [{"universidade": v["Universidade"], "ppg": v["PPG"], "label": v["label"], "mestrado": v["Mestrado"], "doutorado": v["Doutorado"]} for v in data.values()]

def get_analytics_ppg_years(db: Session):
    from sqlalchemy import func
    results = db.query(
        models.University.name,
        models.PPG.nome_programa,
        models.PPG.sigla,
        models.PPG.ano_criacao,
        models.Publication.ano,
        models.Publication.tipo_documento,
        func.count(models.Publication.id).label('count')
    ).join(models.Publication, models.PPG.id == models.Publication.ppg_id)\
     .join(models.University, models.PPG.university_id == models.University.id)\
     .filter(models.Publication.ano.isnot(None))\
     .group_by(models.University.name, models.PPG.nome_programa, models.PPG.sigla, models.PPG.ano_criacao, models.Publication.ano, models.Publication.tipo_documento)\
     .order_by(models.University.name, models.PPG.nome_programa, models.PPG.sigla, models.PPG.ano_criacao, models.Publication.ano).all()
     
    data = {}
    for uni_name, ppg_name, sigla, ano_criacao, ano, tipo, count in results:
        key = (uni_name, ppg_name)
        if key not in data:
            label = f"{uni_name}/{sigla}" if sigla else uni_name
            data[key] = {"anos": {}, "Universidade": uni_name, "PPG": ppg_name, "label": label, "ano_criacao": ano_criacao}
            
        ano_int = int(ano)
        if ano_int not in data[key]["anos"]:
            data[key]["anos"][ano_int] = {"total": 0, "mestrado": 0, "doutorado": 0}
            
        data[key]["anos"][ano_int]["total"] += count
        
        t = (tipo or "").lower()
        if "disserta" in t or "mestrado" in t:
            data[key]["anos"][ano_int]["mestrado"] += count
        elif "tese" in t or "doutorado" in t:
            data[key]["anos"][ano_int]["doutorado"] += count
        
    return [{"universidade": v["Universidade"], "ppg": v["PPG"], "label": v["label"], "ano_criacao": v["ano_criacao"], "anos": v["anos"]} for v in data.values()]

def get_analytics_ppg_missing(db: Session):
    from sqlalchemy import func, case
    
    # Check if string is null, entirely whitespace, 'n/a', etc.
    resumo_nulo = case(
        ((models.Publication.resumo == None) | (models.Publication.resumo == '') | (models.Publication.resumo == 'N/A') | (models.Publication.resumo == 'n/a'), 1),
        else_=0
    )
    palavras_nulas = case(
        ((models.Publication.palavras_chave == None) | (models.Publication.palavras_chave == '') | (models.Publication.palavras_chave == 'N/A') | (models.Publication.palavras_chave == 'n/a'), 1),
        else_=0
    )
    
    results = db.query(
        models.University.name,
        models.PPG.nome_programa,
        func.sum(resumo_nulo).label('falta_resumo'),
        func.sum(palavras_nulas).label('falta_palavras_chave')
    ).join(models.Publication, models.PPG.id == models.Publication.ppg_id)\
     .join(models.University, models.PPG.university_id == models.University.id)\
     .group_by(models.University.name, models.PPG.nome_programa).all()
     
    return [{"universidade": r[0], "ppg": r[1], "falta_resumo": int(r[2] or 0), "falta_palavras_chave": int(r[3] or 0)} for r in results]

