import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backend.database.connection import SessionLocal
from backend.database.models import Publication, PPG, University

def report_unupdated():
    db = SessionLocal()
    try:
        unijui = db.query(University).filter(University.name == "UNIJUÍ").first()
        if not unijui:
            return
            
        ppgs = db.query(PPG).filter(PPG.university_id == unijui.id).all()
        ppg_ids = [p.id for p in ppgs]
        
        pubs = db.query(Publication).filter(Publication.ppg_id.in_(ppg_ids)).all()
        
        missing = []
        for pub in pubs:
            # Consideramos que não foi atualizado se não contiver a porta :8443 com o caminho correto
            is_valid = pub.link_pdf and ":8443/server/api/core/bitstreams/" in pub.link_pdf
            if not is_valid:
                missing.append({
                    "id": pub.id,
                    "titulo": pub.titulo,
                    "link_pdf": pub.link_pdf
                })
                
        # Gerando como Artifact 
        artifact_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".gemini", "antigravity", "brain", "970a8dee-08aa-4357-8d82-fabee53eea90", "relatorio_pdfs.md")
        
        # fallback path caso o diretório não bata exatamente pela execução manual da venv
        if not os.path.exists(os.path.dirname(artifact_path)):
            artifact_path = "relatorio_pdfs_unijui.md"

        with open(artifact_path, "w", encoding="utf-8") as f:
            f.write("# Relatório de PDFs não atualizados (UNIJUÍ)\n\n")
            f.write(f"**Total de publicações sem o link corrigido:** {len(missing)}\n\n")
            
            if missing:
                f.write("| ID | Título | Link Atual (se houver) |\n")
                f.write("|---|---|---|\n")
                for m in missing:
                    link = m['link_pdf'] if m['link_pdf'] else "*Nenhum (Vazio)*"
                    f.write(f"| {m['id']} | {m['titulo']} | {link} |\n")
            else:
                f.write("> [!TIP]\n> Todas as publicações identificadas possuem um link referenciando o DSpace REST API corretamente na porta 8443.\n")
                
        print(f"Relatório gerado em: {os.path.abspath(artifact_path)}")
                
    except Exception as e:
        print(f"Erro: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    report_unupdated()
