import sys
import os

# Adiciona o diretório raiz ao sys.path para importações dos módulos do backend
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.database.connection import SessionLocal
from backend.database import models
from tqdm import tqdm

def fix_uems_references():
    db = SessionLocal()
    try:
        # PPG ID 30 é o da UEMS (Desenvolvimento Regional e de Sistemas Produtivos) no banco
        uems_publications = db.query(models.Publication).filter(models.Publication.ppg_id == 30).all()
        
        print(f"Encontradas {len(uems_publications)} publicações da UEMS para processar.")
        
        updated_count = 0
        for pub in tqdm(uems_publications, desc="Atualizando referências"):
            # Só atualiza se a referência estiver vazia, for 'N/A' ou se o usuário quiser forçar (aqui vamos atualizar todas que não seguem o padrão)
            # Para segurança, vamos atualizar apenas as que estão nulas ou 'N/A' primeiro, 
            # ou todas conforme solicitado: "ajustes o que já está no banco"
            
            if pub.autor and pub.titulo and pub.ano:
                try:
                    parts = pub.autor.split()
                    if parts:
                        surname = parts[-1].upper()
                        first_names = " ".join(parts[:-1])
                        new_ref = f"{surname}, {first_names}. {pub.titulo}. {pub.ano}."
                        
                        if pub.referencia != new_ref:
                            pub.referencia = new_ref
                            updated_count += 1
                except Exception as e:
                    print(f"Erro ao processar ID {pub.id}: {e}")

        db.commit()
        print(f"\nSucesso! {updated_count} referências da UEMS foram atualizadas no banco de dados.")
        
    except Exception as e:
        print(f"Erro geral: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    fix_uems_references()
