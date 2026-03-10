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
        
        # PPG filter - requires join with PPG
        if filters.get('ppg'):
            query = query.join(models.Publication.ppg)
            query = query.filter(models.PPG.nome_programa.ilike(f"%{filters['ppg']}%"))
        
        # Sigla filter - requires join with PPG
        if filters.get('sigla'):
            query = query.join(models.Publication.ppg)
            query = query.filter(models.PPG.sigla.ilike(f"%{filters['sigla']}%"))
        
    total = query.count()
    
    # Sorting logic - handle related table fields
    sort_column = None
    if sort_by in ['universidade', 'ppg', 'sigla']:
        query = query.join(models.Publication.ppg)
        if sort_by == 'universidade':
            query = query.join(models.PPG.university)
            sort_column = models.University.name
        elif sort_by == 'ppg':
            sort_column = models.PPG.nome_programa
        elif sort_by == 'sigla':
            sort_column = models.PPG.sigla
    else:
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
    return [
        {
            "universidade": v["Universidade"], 
            "ppg": v["PPG"], 
            "label": v["label"], 
            "mestrado": v["Mestrado"], 
            "doutorado": v["Doutorado"],
            "total": v["Mestrado"] + v["Doutorado"]
        } for v in data.values()
    ]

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

def get_analytics_keywords(db: Session, limit: int = 50):
    import re
    # Fetch all non-null keywords
    publications = db.query(models.Publication.palavras_chave).filter(
        models.Publication.palavras_chave.isnot(None),
        models.Publication.palavras_chave != '',
        models.Publication.palavras_chave != 'N/A',
        models.Publication.palavras_chave != 'n/a'
    ).all()

    keyword_counts = {}
    
    for (keywords_str,) in publications:
        if keywords_str:
            # Split by comma or semicolon
            keywords = re.split(r'[,;]\s*', keywords_str)
            for kw in keywords:
                cleaned = kw.strip().title()
                if cleaned and len(cleaned) > 2:
                    keyword_counts[cleaned] = keyword_counts.get(cleaned, 0) + 1
                    
    # Sort descending and limit
    sorted_keywords = sorted(keyword_counts.items(), key=lambda x: x[1], reverse=True)
    
    return {
        "total": len(keyword_counts),
        "keywords": [{"palavra": k, "frequencia": v} for k, v in sorted_keywords[:limit]]
    }

def get_analytics_keywords_by_ppg(db: Session):
    from sqlalchemy import func
    import re
    from collections import Counter

    # Fetch all publications with PPG and University info
    publications = db.query(
        models.University.name.label('university_name'),
        models.PPG.nome_programa,
        models.PPG.sigla,
        models.Publication.palavras_chave
    ).join(models.Publication, models.PPG.id == models.Publication.ppg_id)\
     .join(models.University, models.PPG.university_id == models.University.id).all()

    # Group keywords and count publications by PPG AND Year
    ppg_data = {}
    for uni_name, ppg_name, sigla, kw_str, year in db.query(
        models.University.name,
        models.PPG.nome_programa,
        models.PPG.sigla,
        models.Publication.palavras_chave,
        models.Publication.ano
    ).join(models.Publication, models.PPG.id == models.Publication.ppg_id)\
     .join(models.University, models.PPG.university_id == models.University.id).all():
        
        key = (uni_name, ppg_name, sigla)
        if key not in ppg_data:
            ppg_data[key] = {
                "Geral": {"total_pubs": 0, "keywords": Counter()},
                "years": {}
            }
        
        # Add to General
        ppg_data[key]["Geral"]["total_pubs"] += 1
        
        # Add to specific year if available
        if year:
            if year not in ppg_data[key]["years"]:
                ppg_data[key]["years"][year] = {"total_pubs": 0, "keywords": Counter()}
            ppg_data[key]["years"][year]["total_pubs"] += 1

        if kw_str and kw_str not in ['N/A', 'n/a', '']:
            keywords = re.split(r'[,;]\s*', kw_str)
            for kw in keywords:
                cleaned = kw.strip().title()
                if cleaned and len(cleaned) > 2:
                    # Add to General
                    ppg_data[key]["Geral"]["keywords"][cleaned] += 1
                    # Add to specific year
                    if year:
                        ppg_data[key]["years"][year]["keywords"][cleaned] += 1

    # Format result
    result = []
    for (uni_name, ppg_name, sigla), stats in ppg_data.items():
        label = f"{uni_name}/{sigla}" if sigla else f"{uni_name}/{ppg_name}"
        
        # Calculate total keywords
        total_keywords_all = sum(stats["Geral"]["keywords"].values())
        
        # Format general top keywords
        general_top = [{"palavra": k, "frequencia": v} for k, v in stats["Geral"]["keywords"].most_common(50)]
        
        # Format years breakdown
        years_breakdown = {}
        for year, year_stats in stats["years"].items():
            years_breakdown[str(year)] = {
                "total_publications": year_stats["total_pubs"],
                "total_keywords": sum(year_stats["keywords"].values()),
                "top_keywords": [{"palavra": k, "frequencia": v} for k, v in year_stats["keywords"].most_common(50)]
            }
        
        result.append({
            "universidade": uni_name,
            "ppg": ppg_name,
            "sigla": sigla,
            "label": label,
            "total_publications": stats["Geral"]["total_pubs"],
            "total_keywords": total_keywords_all,
            "years_data": {
                "Geral": {
                    "total_publications": stats["Geral"]["total_pubs"],
                    "total_keywords": total_keywords_all,
                    "top_keywords": general_top
                },
                **years_breakdown
            }
        })

    return sorted(result, key=lambda x: x["total_publications"], reverse=True)

def get_analytics_keywords_by_year(db: Session):
    import re
    from collections import Counter

    # Fetch all publications with year and keywords
    publications = db.query(
        models.Publication.ano,
        models.Publication.palavras_chave
    ).filter(models.Publication.ano.isnot(None)).all()

    # Group keywords and count publications by year
    year_data = {}
    for year, kw_str in publications:
        if year not in year_data:
            year_data[year] = {"total_pubs": 0, "keywords": Counter()}
        
        year_data[year]["total_pubs"] += 1
        
        if kw_str and kw_str not in ['N/A', 'n/a', '']:
            # Split by comma or semicolon
            keywords = re.split(r'[,;]\s*', kw_str)
            for kw in keywords:
                cleaned = kw.strip().title()
                if cleaned and len(cleaned) > 2:
                    year_data[year]["keywords"][cleaned] += 1

    # Format result
    result = []
    for year, stats in year_data.items():
        # Get top 50 keywords WITH counts (expanded limit)
        top_kws = [{"palavra": k, "frequencia": v} for k, v in stats["keywords"].most_common(50)]
        
        result.append({
            "year": year,
            "top_keywords": top_kws,
            "total_publications": stats["total_pubs"],
            "total_keywords": sum(stats["keywords"].values())
        })

    # Sort by year descending for the table
    return sorted(result, key=lambda x: x["year"], reverse=True)

def get_analytics_keywords_by_grade(db: Session):
    import re
    from collections import Counter
    
    # Initialize data for grades 1 to 7
    grade_data = {str(i): {"total_pubs": 0, "keywords": Counter()} for i in range(1, 8)}
    
    # Fetch publications with their PPG grade
    results = db.query(
        models.PPG.nota_capes,
        models.Publication.palavras_chave
    ).join(models.Publication, models.PPG.id == models.Publication.ppg_id).all()
    
    for nota, kw_str in results:
        # Normalize grade - some might be numbers, some strings
        if not nota:
            continue
            
        cleaned_nota = str(nota).strip()
        if cleaned_nota not in grade_data:
            # We only care about 1-7 as per objective, but let's handle unexpected
            continue
            
        grade_data[cleaned_nota]["total_pubs"] += 1
        
        if kw_str and kw_str not in ['N/A', 'n/a', '']:
            keywords = re.split(r'[,;]\s*', kw_str)
            for kw in keywords:
                cleaned_kw = kw.strip().title()
                if cleaned_kw and len(cleaned_kw) > 2:
                    grade_data[cleaned_nota]["keywords"][cleaned_kw] += 1
                    
    # Format result
    result = []
    for grade in sorted(grade_data.keys()):
        stats = grade_data[grade]
        top_kws = [{"palavra": k, "frequencia": v} for k, v in stats["keywords"].most_common(50)]
        
        result.append({
            "nota": grade,
            "top_keywords": top_kws,
            "total_publications": stats["total_pubs"],
            "total_keywords": sum(stats["keywords"].values())
        })
        
    return result

def get_analytics_sample(db: Session):
    import pandas as pd
    import os
    from sqlalchemy import func
    
    # Try different paths for robustness
    paths_to_try = [
        r'c:\Users\vande\Documents\Mestrado Alana\Maiko-dissertação\Scraping Teses e Dissertações\Informações PPGs.xlsx',
        'Informações PPGs.xlsx',
        '../Informações PPGs.xlsx',
        os.path.join(os.getcwd(), 'Informações PPGs.xlsx')
    ]
    
    excel_path = None
    for p in paths_to_try:
        if os.path.exists(p):
            excel_path = p
            break
            
    if not excel_path:
        print(f"CRITICAL: Excel file not found in any of these paths: {paths_to_try}. Current CWD: {os.getcwd()}")
        return []
    
    try:
        print(f"Loading sample from: {excel_path}")
        df_excel = pd.read_excel(excel_path)
        # Handle NaN values
        df_excel = df_excel.where(pd.notnull(df_excel), None)
        print(f"Successfully loaded {len(df_excel)} rows from sample.")
    except Exception as e:
        print(f"Error reading Excel at {excel_path}: {e}")
        return []

    # Get DB data with counts
    results = db.query(
        models.University.name.label('universidade'),
        models.PPG.nome_programa.label('ppg'),
        models.PPG.sigla.label('sigla'),
        models.PPG.id.label('ppg_id'),
        func.count(models.Publication.id).label('total_pubs')
    ).join(models.PPG, models.University.id == models.PPG.university_id)\
     .outerjoin(models.Publication, models.PPG.id == models.Publication.ppg_id)\
     .group_by(models.University.name, models.PPG.nome_programa, models.PPG.sigla, models.PPG.id).all()
    
    from sqlalchemy import or_
    
    db_data = []
    for r in results:
        # Get specific counts for docs
        teses = db.query(models.Publication).filter(models.Publication.ppg_id == r.ppg_id, models.Publication.tipo_documento.ilike('%tese%')).count()
        dissertacoes = db.query(models.Publication).filter(models.Publication.ppg_id == r.ppg_id, models.Publication.tipo_documento.ilike('%disserta%')).count()
        
        # Check for incomplete data if there are publications
        status_mapeamento = "nao_mapeado"
        if r.total_pubs > 0:
            # Columns to check for NULL or 'N/A' (excluding coorientador, autores_secundarios, caminho_local)
            mandatory_cols = [
                models.Publication.tipo_documento,
                models.Publication.autor,
                models.Publication.titulo,
                models.Publication.orientador,
                models.Publication.referencia,
                models.Publication.palavras_chave,
                models.Publication.ano,
                models.Publication.link_pdf,
                models.Publication.resumo,
                models.Publication.assuntos
            ]
            
            incomplete_query = db.query(models.Publication).filter(
                models.Publication.ppg_id == r.ppg_id,
                or_(*[or_(col == None, col == 'N/A') for col in mandatory_cols])
            )
            
            if incomplete_query.count() > 0:
                status_mapeamento = "incompleto"
            else:
                status_mapeamento = "mapeado"

        db_data.append({
            "universidade": r.universidade, 
            "ppg": r.ppg, 
            "sigla": r.sigla, 
            "ppg_id": r.ppg_id,
            "total_pubs": r.total_pubs,
            "teses": teses,
            "dissertacoes": dissertacoes,
            "status_mapeamento": status_mapeamento
        })
    
    final_sample = []
    
    for _, row in df_excel.iterrows():
        # Match by normalized name
        u_name = str(row['IES2']).strip().upper()
        p_name = str(row['Programa2']).strip().upper()
        
        match = next((db_row for db_row in db_data 
                     if db_row['universidade'].strip().upper() == u_name 
                     and db_row['ppg'].strip().upper() == p_name), None)
        
        # Mapeamento de Notas 2025 fornecido pelo usuário (ajustado para os nomes no Excel)
        grades_2025_map = {
            ("UNIOESTE", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E AGRONEGÓCIO"): "6",
            ("UNISC", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "6",
            ("UFRJ", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO URBANO E REGIONAL"): "5",
            ("UFRGS", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO URBANO E REGIONAL"): "5",
            ("UNIJUÍ", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
            ("FURB", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
            ("UFT", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
            ("UCAM", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO REGIONAL E GESTÃO DA CIDADE"): "5",
            ("UTFPR", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
            ("UNIFACS", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E URBANO"): "4",
            ("UNITAU", "PROGRAMA DE PÓS-GRADUAÇÃO EM GESTÃO E DESENVOLVIMENTO REGIONAL"): "4",
            ("UNIVAP", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO URBANO E REGIONAL"): "4",
            ("PUC GOIÁS", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E DIREITO À CIDADE"): "4",
            ("UNC", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "4",
            ("UFRN", "PROGRAMA DE PÓS-GRADUAÇÃO EM ESTUDOS URBANOS E REGIONAIS"): "4",
            ("UNITAU", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO E DESENVOLVIMENTO REGIONAL"): "4",
            ("FACCAT", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "4",
            ("UNIALFA", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "3",
            ("UEPB", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "3",
            ("UEMA", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO SOCIOESPACIAL E REGIONAL"): "3",
            ("UEMS", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E DE SISTEMAS PRODUTIVOS"): "3",
            ("UFF", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL, AMBIENTE E POLÍTICAS PÚBLICAS"): "3",
            ("CEFET-RJ", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E SISTEMAS PRODUTIVOS"): "3",
            ("UFRGS-LITORAL NORTE", "PROGRAMA DE PÓS-GRADUAÇÃO EM DINÂMICAS REGIONAIS E DESENVOLVIMENTO"): "3",
            ("UEMG", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E MEIO AMBIENTE"): "3",
            ("UNIFESSPA", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO E DESENVOLVIMENTO REGIONAL E URBANO NA AMAZÔNIA"): "3",
            ("UFNT", "PROGRAMA DE PÓS-GRADUAÇÃO EM DEMANDAS POPULARES E DINÂMICAS REGIONAIS"): "3"
        }
        
        match_key = (u_name, p_name)
        nota_2025 = grades_2025_map.get(match_key, "-")

        item = {
            "universidade": row['IES2'],
            "ppg": row['Programa2'],
            "sigla": row['Sigla2'],
            "nota_capes": row['Nota Parcial 2025 (Avaliação Quadrienal CAPES)'],
            "nota_2025": nota_2025,
            "ano_criacao": row['Ano de Criação'],
            "oferta": row['Oferta'],
            "area": row['Área de Concentração'],
            "linhas": row['Linhas de Pesquisa'],
            "fonte": row['Fonte'],
            "no_banco": match is not None,
            "status_mapeamento": match['status_mapeamento'] if match else "nao_mapeado",
            "total_pubs": match['total_pubs'] if match else 0,
            "teses": match['teses'] if match else 0,
            "dissertacoes": match['dissertacoes'] if match else 0
        }
        final_sample.append(item)
        
    return final_sample

def get_capes_stats(db: Session):
    from sqlalchemy import func
    
    def count_by_period(column):
        results = db.query(column, func.count(models.PPG.id)).group_by(column).all()
        # Create a dict with scores 3-7 (standard CAPES)
        counts = {str(i): 0 for i in range(1, 8)}
        for score, count in results:
            if score and str(score) in counts:
                counts[str(score)] = count
        return counts

    return {
        "2021_2024": count_by_period(models.PPG.nota_2021_2024),
        "2025_2028": count_by_period(models.PPG.nota_2025_2028)
    }

def get_programs_by_grade(db: Session, grade: str, period: str):
    column = models.PPG.nota_2021_2024 if period == "2021_2024" else models.PPG.nota_2025_2028
    
    results = db.query(
        models.University.name.label('universidade'),
        models.University.acronym,
        models.PPG.nome_programa,
        models.PPG.sigla
    ).join(models.University, models.PPG.university_id == models.University.id)\
     .filter(column == grade).all()
     
    return [
        {
            "universidade": r.universidade,
            "sigla_ies": r.acronym,
            "programa": r.nome_programa,
            "sigla_ppg": r.sigla
        } for r in results
    ]
