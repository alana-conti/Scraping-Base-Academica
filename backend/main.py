from fastapi import FastAPI, Depends, BackgroundTasks, HTTPException, Query
from typing import List, Optional
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, joinedload
from .database import models, connection, crud, dtos
import json
from .scrapers.base import BaseScraper
from .scrapers.furb import FurbScraper
from .scrapers.unisc import UniscScraper
from .scrapers.utfpr import UtfprScraper
from .scrapers.uft import UftScraper
from .scrapers.unifacs import UnifacsScraper
from .scrapers.unioeste import UnioesteScraper
from .scrapers.ufnt import UfntScraper
from .scrapers.cefet import CefetScraper
from .scrapers.ufrj import UFRJScraper
from .scrapers.ufrj_pantheon import UFRJPantheonScraper
from .scrapers.uema import UemaScraper
from .scrapers.uems import UemsScraper
from .scrapers.faccat import FaccatScraper
from .scrapers.uff import UffScraper
from .scrapers.ufrgs import UfrgsScraper
from .scrapers.ucam import UcamScraper
from .scrapers.unijui import UnijuiScraper
from .scrapers.unialfa import UnialfaScraper
from .scrapers.univap import UnivapScraper
from .scrapers.pucgoias import PucGoiasScraper
from .scrapers.ufrn import UfrnScraper
from .scrapers.uepb import UepbScraper
from .scrapers.unc import UncScraper
from .scrapers.unifesspa import UnifesspaScraper
from .scrapers.uemg import UemgScraper
from .scrapers.unitau import UnitauScraper
import pandas as pd
from fastapi.responses import FileResponse
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

import re

def sanitize_for_excel(text):
    if not isinstance(text, str):
        return text
    # Remove characters that are not allowed in XML 1.0 (Excel format)
    # This includes control characters that often appear in PDFs or botched scrapes
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x84\x86-\x9f]', '', text)

app = FastAPI(title="Academic Scraper API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Scraper registry: maps university key to its scraper class
SCRAPERS: dict[str, type[BaseScraper]] = {
    #"furb": FurbScraper,
    #"unisc": UniscScraper,
    #"utfpr": UtfprScraper,
    #"uft": UftScraper,
    #"unifacs": UnifacsScraper,
    #"unioeste": UnioesteScraper,
    #"ufnt": UfntScraper,
    #"cefet": CefetScraper,
    #"ufrj_pre": UFRJScraper,
    #"uema": UemaScraper,
    #"uems": UemsScraper,
    #"faccat": FaccatScraper,
    #"uff": UffScraper,
    #"ufrgs": UfrgsScraper,
    #"unijui": UnijuiScraper,
    #"unialfa": UnialfaScraper,
    #"univap": UnivapScraper,
    #"pucgoias": PucGoiasScraper,
    #"ufrn": UfrnScraper,
    #"uepb": UepbScraper,
    #"unc": UncScraper,
    #"ucam": UcamScraper,
    #"unifesspa": UnifesspaScraper,
    #"uemg": UemgScraper,
    "unitau": UnitauScraper,
    "ufrj_pos": UFRJPantheonScraper,
}

# Initialize DB
models.Base.metadata.create_all(bind=connection.engine)

def get_db():
    db = connection.SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/")
def read_root():
    return {"message": "Academic Scraper API is running"}

def run_scraper_task(scraper: BaseScraper):
    university_name = scraper.university_name
    print(f"Starting {university_name} scraping task...")
    db = connection.SessionLocal()
    try:
        # Global title-based de-duplication
        existing_data = set(crud.get_all_publication_titles(db))
        print(f"Loaded {len(existing_data)} titles for de-duplication. New titles will be processed.")

        data = scraper.run(existing_urls=existing_data)
        print(f"DEBUG: Scraper returned {len(data)} items")
        
        # 1. Get/Create University
        uni = crud.get_or_create_university(db, name=university_name.upper(), region=scraper.region or "Sul")
        
        # 2. Get/Create PPG (Associated with this specific University). Can be overridden per-item.
        default_ppg = None
        if scraper.ppg_name and scraper.ppg_name.lower() != "unknown":
            default_ppg = crud.get_or_create_ppg(db, name=scraper.ppg_name, university_id=uni.id)
        count = 0
        for item in data:
            print(f"DEBUG: Saving record {count+1}/{len(data)}: {item.get('titulo', 'No Title')}")
            # Get the ppg_name from item if it exists and remove it so it doesn't crash SQLAlchemy
            item_ppg_name = item.pop("ppg_name", scraper.ppg_name)
            current_ppg = crud.get_or_create_ppg(db, name=item_ppg_name, university_id=uni.id)
            
            # Defensive check: Filter out any keys that are not in the Publication model
            valid_columns = [c.name for c in models.Publication.__table__.columns]
            filtered_item = {k: v for k, v in item.items() if k in valid_columns}
            
            # 4. Create Publication associated with PPG
            crud.create_publication(db, filtered_item, current_ppg.id)
            count += 1
        
        print(f"Finished {university_name} scraping. Saved {count} records.")
    except Exception as e:
        print(f"Error during scraping: {e}")
    finally:
        db.close()

class ScrapeRequest(BaseModel):
    universities: Optional[List[str]] = None

@app.get("/scrapers")
def get_scrapers():
    # Retorna a lista de scrapers disponíveis (chaves do dicionário)
    result = []
    for key in SCRAPERS.keys():
        if key == "ufrj_pre": name = "UFRJ (Pré-2018)"
        elif key == "ufrj_pos": name = "UFRJ (Pós-2018)"
        elif key == "pucgoias": name = "PUC GOIÁS"
        else: name = key.upper()
        result.append({"id": key, "name": name})
    return result

@app.post("/scrape")
def trigger_scrape_multiple(request: ScrapeRequest = None):
    results = {}
    
    # Se a lista de universidades for fornecida e não for vazia, usamos ela. Caso contrário, usamos todas.
    target_scrapers = {}
    if request and request.universities:
        for u in request.universities:
            if u.lower() in SCRAPERS:
                target_scrapers[u.lower()] = SCRAPERS[u.lower()]
    else:
        target_scrapers = SCRAPERS
        
    for key, scraper_class in target_scrapers.items():
        try:
            scraper = scraper_class()
            run_scraper_task(scraper)
            results[key] = "success"
        except Exception as e:
            results[key] = f"failed: {str(e)}"
    return {"message": "Scraping finished", "results": results}

@app.post("/scrape/{university}")
def trigger_scrape(university: str):
    scraper_class = SCRAPERS.get(university.lower())
    if not scraper_class:
        raise HTTPException(
            status_code=404,
            detail=f"Scraper '{university}' not found. Available: {list(SCRAPERS.keys())}"
        )
    try:
        scraper = scraper_class()
        run_scraper_task(scraper)
        return {"message": f"{university.upper()} scraping finished successfully"}
    except Exception as e:
        return {"message": f"Scraping failed: {str(e)}"}

@app.get("/publications/")
def read_publications(
    skip: int = 0, 
    limit: int = 100, 
    type: str = None, 
    sort_by: str = 'id',
    order: str = 'asc',
    filters: str = None,
    search: str = None,
    db: Session = Depends(get_db)
):
    filters_dict = None
    if filters:
        try:
            filters_dict = json.loads(filters)
        except json.JSONDecodeError:
            pass
    
    result = crud.get_publications(db, skip=skip, limit=limit, type_filter=type, sort_by=sort_by, order=order, filters=filters_dict, search=search)
    
    # Map to DTO
    publications_dto = []
    for pub in result["data"]:
        pub_data = {
            "id": pub.id,
            "tipo_documento": pub.tipo_documento,
            "autor": pub.autor,
            "titulo": pub.titulo,
            "orientador": pub.orientador,
            "coorientador": pub.coorientador,
            "referencia": pub.referencia,
            "assuntos": pub.assuntos,
            "autores_secundarios": pub.autores_secundarios,
            "link_pdf": pub.link_pdf,
            "palavras_chave": pub.palavras_chave,
            "fonte_url": pub.fonte_url,
            "ano": pub.ano,
            "caminho_local": pub.caminho_local,
            "resumo": pub.resumo,
            "scraped_at": pub.scraped_at,
            "ppg": pub.ppg.nome_programa if pub.ppg else "N/A",
            "sigla": pub.ppg.sigla if pub.ppg else "N/A",
            "universidade": pub.ppg.university.name if pub.ppg and pub.ppg.university else "N/A"
        }
        publications_dto.append(dtos.PublicationDTO(**pub_data))
    
    return {"data": publications_dto, "total": result["total"]}

@app.get("/publications/{pub_id}/pdf")
def get_pdf(pub_id: int, part: int = 1, db: Session = Depends(get_db)):
    pub = crud.get_publication(db, pub_id)
    if not pub or not pub.caminho_local:
        raise HTTPException(status_code=404, detail="PDF não encontrado no Drive")
    
    paths = [p.strip() for p in pub.caminho_local.split('|')]
    if part < 1 or part > len(paths):
        raise HTTPException(status_code=404, detail=f"Parte {part} não encontrada")
    
    filepath = paths[part-1]
    
    if not os.path.exists(filepath):
        # Tenta sanitizar o caminho se for Windows
        filepath = filepath.replace('\\', '/')
        if not os.path.exists(filepath):
             raise HTTPException(status_code=404, detail=f"Arquivo não encontrado no disco: {filepath}")
             
    return FileResponse(filepath, media_type='application/pdf')

@app.get("/stats")
def read_stats(db: Session = Depends(get_db)):
    return crud.get_publication_stats(db)

@app.get("/universities/")
def read_universities(db: Session = Depends(get_db)):
    universities = db.query(models.University).all()
    return [{"id": u.id, "name": u.name, "region": u.region} for u in universities]

@app.get("/export/csv")
def export_csv(
    type: str = None, 
    sort_by: str = 'id',
    order: str = 'asc',
    filters: str = None,
    ids: str = None,
    search: str = None,
    db: Session = Depends(get_db)
):
    ids_list = None
    if ids:
        try:
            ids_list = json.loads(ids)
        except json.JSONDecodeError:
            pass

    if ids_list:
        # If specific IDs are selected, ignore other filters
        pubs = db.query(models.Publication).options(
            joinedload(models.Publication.ppg).joinedload(models.PPG.university)
        ).filter(models.Publication.id.in_(ids_list)).all()
    else:
        filters_dict = None
        if filters:
            try:
                filters_dict = json.loads(filters)
            except json.JSONDecodeError:
                pass
                
        # Use crud.get_publications but without limit to get all filtered data
        result = crud.get_publications(db, limit=None, type_filter=type, sort_by=sort_by, order=order, filters=filters_dict, search=search)
        pubs = result["data"]
    
    # Convert to list of dicts
    data = []
    for p in pubs:
        data.append({
            "ID": p.id,
            "Universidade": p.ppg.university.name if p.ppg and p.ppg.university else "N/A",
            "PPG": p.ppg.nome_programa if p.ppg else "N/A",
            "Sigla": p.ppg.sigla if p.ppg else "N/A",
            "Tipo_documento": p.tipo_documento,
            "Autor": p.autor,
            "Título": p.titulo,
            "Orientador": p.orientador,
            "Coorientador": p.coorientador,
            "Referência": p.referencia,
            "Assuntos": p.assuntos,
            "Palavras_Chave": p.palavras_chave,
            "Link_PDF": p.link_pdf,
            "Fonte_URL": p.fonte_url,
            "Ano": p.ano,
            "Caminho_Local": p.caminho_local,
            "Resumo": p.resumo
        })
    
    df = pd.DataFrame(data)
    filename = f"export_academic_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    filepath = os.path.join(os.getcwd(), filename)
    df.to_csv(filepath, index=False, encoding='utf-8-sig')
    
    return FileResponse(filepath, media_type='text/csv', filename=filename)

@app.get("/export/excel")
def export_excel(
    type: str = None, 
    sort_by: str = 'id',
    order: str = 'asc',
    filters: str = None,
    ids: str = None,
    search: str = None,
    db: Session = Depends(get_db)
):
    ids_list = None
    if ids:
        try:
            ids_list = json.loads(ids)
        except json.JSONDecodeError:
            pass

    if ids_list:
        pubs = db.query(models.Publication).options(
            joinedload(models.Publication.ppg).joinedload(models.PPG.university)
        ).filter(models.Publication.id.in_(ids_list)).all()
    else:
        filters_dict = None
        if filters:
            try:
                filters_dict = json.loads(filters)
            except json.JSONDecodeError:
                pass
                
        # Use crud.get_publications but without limit to get all filtered data
        result = crud.get_publications(db, limit=None, type_filter=type, sort_by=sort_by, order=order, filters=filters_dict, search=search)
        pubs = result["data"]
    
    data = []
    for p in pubs:
        data.append({
            "ID": p.id,
            "Universidade": sanitize_for_excel(p.ppg.university.name if p.ppg and p.ppg.university else "N/A"),
            "PPG": sanitize_for_excel(p.ppg.nome_programa if p.ppg else "N/A"),
            "Sigla": sanitize_for_excel(p.ppg.sigla if p.ppg else "N/A"),
            "Tipo_documento": sanitize_for_excel(p.tipo_documento),
            "Autor": sanitize_for_excel(p.autor),
            "Título": sanitize_for_excel(p.titulo),
            "Orientador": sanitize_for_excel(p.orientador),
            "Coorientador": sanitize_for_excel(p.coorientador),
            "Referência": sanitize_for_excel(p.referencia),
            "Assuntos": sanitize_for_excel(p.assuntos),
            "Palavras_Chave": sanitize_for_excel(p.palavras_chave),
            "Link_PDF": p.link_pdf,
            "Fonte_URL": p.fonte_url,
            "Ano": p.ano,
            "Caminho_Local": p.caminho_local,
            "Resumo": sanitize_for_excel(p.resumo)
        })
    
    try:
        df = pd.DataFrame(data)
        filename = f"export_academic_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        filepath = os.path.join(os.getcwd(), filename)
        df.to_excel(filepath, index=False, engine='openpyxl')
        return FileResponse(filepath, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename=filename)
    except Exception as e:
        log_path = r"c:\Users\vande\Documents\Mestrado Alana\Maiko-dissertação\Scraping Teses e Dissertações\backend\export_error.log"
        with open(log_path, "a") as f:
            f.write(f"{datetime.now()}: Error exporting to Excel: {str(e)}\n")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/analytics/ppg-types")
def analytics_ppg_types(db: Session = Depends(get_db)):
    return crud.get_analytics_ppg_types(db)

@app.get("/analytics/ppg-years")
def analytics_ppg_years(db: Session = Depends(get_db)):
    return crud.get_analytics_ppg_years(db)

@app.get("/analytics/ppg-missing")
def analytics_ppg_missing(db: Session = Depends(get_db)):
    return crud.get_analytics_ppg_missing(db)

@app.get("/analytics/keywords")
def analytics_keywords(limit: int = 50, db: Session = Depends(get_db)):
    return crud.get_analytics_keywords(db, limit)

@app.get("/analytics/keywords-by-ppg")
def analytics_keywords_by_ppg(db: Session = Depends(get_db)):
    return crud.get_analytics_keywords_by_ppg(db)

@app.get("/analytics/keywords-by-year")
def analytics_keywords_by_year(db: Session = Depends(get_db)):
    return crud.get_analytics_keywords_by_year(db)

@app.get("/analytics/keywords-by-grade")
def analytics_keywords_by_grade(year: Optional[int] = None, db: Session = Depends(get_db)):
    return crud.get_analytics_keywords_by_grade(db, year)

@app.get("/analytics/keywords-by-region")
def analytics_keywords_by_region(year: Optional[int] = None, db: Session = Depends(get_db)):
    return crud.get_analytics_keywords_by_region(db, year)

@app.get("/analytics/stats-by-grade")
def analytics_stats_by_grade(db: Session = Depends(get_db)):
    return crud.get_analytics_stats_by_grade(db)

@app.get("/analytics/stats-by-region")
def analytics_stats_by_region(db: Session = Depends(get_db)):
    return crud.get_analytics_stats_by_region(db)

@app.get("/analytics/keywords-evolution")
def analytics_keywords_evolution(keywords: List[str] = Query(default=[]), db: Session = Depends(get_db)):
    return crud.get_analytics_keyword_evolution(db, keywords)
    
@app.get("/analytics/sample")
def analytics_sample(db: Session = Depends(get_db)):
    return crud.get_analytics_sample(db)

@app.get("/analytics/capes-pyramid")
def read_capes_pyramid(db: Session = Depends(get_db)):
    return crud.get_capes_stats(db)

@app.get("/analytics/programs-by-grade")
def read_programs_by_grade(grade: str, period: str, db: Session = Depends(get_db)):
    return crud.get_programs_by_grade(db, grade, period)

@app.get("/analytics/tracking")
def read_analysis_tracking(db: Session = Depends(get_db)):
    return crud.get_analysis_tracking_stats(db)

class CustomTopicRequest(BaseModel):
    publication_ids: List[int]

@app.post("/analytics/custom-topic")
def analytics_custom_topic(request: CustomTopicRequest, db: Session = Depends(get_db)):
    try:
        return crud.get_custom_topic_analytics(db, request.publication_ids)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
