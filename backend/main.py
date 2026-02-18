from fastapi import FastAPI, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .database import models, connection, crud
from .scrapers.furb import FurbScraper
import pandas as pd
from fastapi.responses import FileResponse
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Academic Scraper API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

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

def run_furb_scraper_task():
    print("Starting FURB scraping task...")
    db = connection.SessionLocal()
    try:
        # Get existing URLs that are fully scraped (have referencia)
        # This allows the scraper to revisit pages that are in DB but missing new fields
        existing_urls = set(crud.get_completed_source_urls(db))
        print(f"Loaded {len(existing_urls)} completed URLs. Incomplete records will be re-scraped.")

        scraper = FurbScraper(existing_urls=existing_urls)
        data = scraper.run()
        
        # 1. Get/Create University
        uni = crud.get_or_create_university(db, name="FURB", region="Sul")
        
        # 2. Get/Create PPG (Hardcoded for now as scraper doesn't extract it)
        # Assuming the search was for "desenvolvimento regional"
        ppg = crud.get_or_create_ppg(db, name="Programa de Pós Graduação em Desenvolvimento Regional")
        
        # 3. Ensure Relationship University <-> PPG
        if ppg not in uni.ppgs:
            uni.ppgs.append(ppg)
            db.commit()
        
        count = 0
        for item in data:
            # 4. Create Publication associated with PPG
            crud.create_publication(db, item, ppg.id)
            count += 1
        
        print(f"Finished FURB scraping. Saved {count} records.")
    except Exception as e:
        print(f"Error during scraping: {e}")
    finally:
        db.close()

@app.post("/scrape/furb")
def trigger_scrape_furb():
    try:
        run_furb_scraper_task()
        return {"message": "Scraping finished successfully"}
    except Exception as e:
        return {"message": f"Scraping failed: {str(e)}"}

@app.get("/publications/")
def read_publications(
    skip: int = 0, 
    limit: int = 100, 
    type: str = None, 
    sort_by: str = 'id',
    order: str = 'asc',
    db: Session = Depends(get_db)
):
    result = crud.get_publications(db, skip=skip, limit=limit, type_filter=type, sort_by=sort_by, order=order)
    return result

@app.get("/stats")
def read_stats(db: Session = Depends(get_db)):
    return crud.get_publication_stats(db)

@app.get("/export/csv")
def export_csv(db: Session = Depends(get_db)):
    # Query all data
    pubs = db.query(models.Publication).all()
    
    # Convert to list of dicts
    data = []
    for p in pubs:
        data.append({
            "Tipo_documento": p.tipo_documento,
            "Autor": p.autor,
            "Título": p.titulo,
            "Orientador": p.orientador,
            "Coorientador": p.coorientador,
            "Referência": p.referencia,
            "Assuntos": p.assuntos,
            "Autores_Secundarios": p.autores_secundarios,
            "Link_PDF": p.link_pdf,
            "Fonte_URL": p.fonte_url,
            "Ano": p.ano,
            "Caminho_Local": p.caminho_local,
            "Resumo_LLM": p.resumo_llm
        })
    
    df = pd.DataFrame(data)
    filename = f"export_academic_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    filepath = os.path.join(os.getcwd(), filename)
    df.to_csv(filepath, index=False, encoding='utf-8-sig')
    
    return FileResponse(filepath, media_type='text/csv', filename=filename)

@app.get("/export/excel")
def export_excel(db: Session = Depends(get_db)):
    pubs = db.query(models.Publication).all()
    data = []
    for p in pubs:
        data.append({
            "Tipo_documento": p.tipo_documento,
            "Autor": p.autor,
            "Título": p.titulo,
            "Orientador": p.orientador,
            "Coorientador": p.coorientador,
            "Referência": p.referencia,
            "Assuntos": p.assuntos,
            "Autores_Secundarios": p.autores_secundarios,
            "Link_PDF": p.link_pdf,
            "Fonte_URL": p.fonte_url,
            "Ano": p.ano,
            "Caminho_Local": p.caminho_local,
            "Resumo_LLM": p.resumo_llm
        })
    
    df = pd.DataFrame(data)
    filename = f"export_academic_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    filepath = os.path.join(os.getcwd(), filename)
    df.to_excel(filepath, index=False)
    
    return FileResponse(filepath, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename=filename)
