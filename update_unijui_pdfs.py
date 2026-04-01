import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backend.database.connection import SessionLocal
from backend.database.models import Publication, PPG, University

def fix_unijui_pdf_links():
    db = SessionLocal()
    with open("update_db.log", "w", encoding="utf-8") as f:
        try:
            unijui = db.query(University).filter(University.name == "UNIJUÍ").first()
            if not unijui:
                f.write("UNIJUÍ não encontrada no banco.\n")
                return
                
            ppgs = db.query(PPG).filter(PPG.university_id == unijui.id).all()
            ppg_ids = [p.id for p in ppgs]
            
            pubs = db.query(Publication).filter(Publication.ppg_id.in_(ppg_ids)).all()
            
            updated_count = 0
            for pub in pubs:
                if pub.link_pdf and ":4000/bitstreams/" in pub.link_pdf and "/download" in pub.link_pdf:
                    new_link = pub.link_pdf.replace(":4000/bitstreams/", ":8443/server/api/core/bitstreams/").replace("/download", "/content")
                    pub.link_pdf = new_link
                    updated_count += 1
                    
            db.commit()
            f.write(f"Sucesso! Atualizados {updated_count} links de PDF da UNIJUÍ no banco de dados.\n")
            
        except Exception as e:
            f.write(f"Erro: {e}\n")
            db.rollback()
        finally:
            db.close()

if __name__ == "__main__":
    fix_unijui_pdf_links()
