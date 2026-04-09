import sys
import os

# Add parent directory to sys.path to allow importing from backend
sys.path.append(os.getcwd())

from backend.database.connection import SessionLocal
from backend.database import models
from sqlalchemy import text

def check_and_fix_numbering():
    db = SessionLocal()
    try:
        # Get all publications sorted by ID
        publications = db.query(models.Publication).order_by(models.Publication.id).all()
        total = len(publications)
        if total == 0:
            print("Nenhuma publicação encontrada no banco de dados.")
            return

        min_id = publications[0].id
        max_id = publications[-1].id
        
        print(f"Total de publicações: {total}")
        print(f"ID Mínimo atual: {min_id}")
        print(f"ID Máximo atual: {max_id}")
        
        current_ids = [p.id for p in publications]
        all_ids_set = set(current_ids)
        
        gaps = []
        for i in range(1, max_id + 1):
            if i not in all_ids_set:
                gaps.append(i)
        
        needs_fix = False
        if min_id != 1 or len(gaps) > 0 or max_id != total:
            needs_fix = True
            
        if not needs_fix:
            print("Os IDs já estão sequenciais e sem lacunas (congruência numérica garantida).")
            return

        print(f"Inconsistências detectadas. Iniciando ajuste para garantir congruência (1 a {total})...")
        
        # Para evitar violação de UNIQUE ao reatribuir IDs, vamos usar um offset temporário
        temp_offset = max_id + 1000000
        
        # Mapeamento para garantir que possamos rastrear se algo mais precisasse ser atualizado
        # (Embora aqui não pareça haver tabelas dependentes do ID da publicação)
        
        # 1. Mover tudo para IDs temporários altos
        for i, pub in enumerate(publications):
            pub.id = temp_offset + i
        db.flush() # Envia as alterações para o banco sem commitar ainda
        
        # 2. Reatribuir IDs finais começando de 1
        for i, pub in enumerate(publications):
            pub.id = i + 1
        db.flush()
        
        # 3. Atualizar o contador de auto-incremento do SQLite
        try:
            db.execute(text("UPDATE sqlite_sequence SET seq = :val WHERE name = 'publications'"), {"val": total})
        except Exception as seq_err:
            print(f"Aviso ao atualizar sqlite_sequence: {seq_err}")
            
        db.commit()
        print(f"Ajuste concluído! Novos limites: 1 a {total}.")
        
    except Exception as e:
        db.rollback()
        print(f"Erro ao processar numbering: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    check_and_fix_numbering()
