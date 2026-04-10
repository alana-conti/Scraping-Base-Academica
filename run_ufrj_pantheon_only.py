import os
from backend.scrapers.ufrj_pantheon import UFRJPantheonScraper
from backend.database import connection, crud

def collect_pantheon_to_db():
    print("============================================================")
    print("  Iniciando Coleta Exclusiva: UFRJ Pantheon (IPPUR)")
    print("============================================================\n")
    
    scraper = UFRJPantheonScraper()
    db = connection.SessionLocal()
    
    try:
        # 1. Carregar títulos para desduplicação antecipada
        existing_titles = crud.get_all_publication_titles(db)
        # Normalizar para comparação segura
        titles_set = {t.lower().strip() for t in existing_titles}
        print(f"Desduplicação ativa: {len(titles_set)} títulos carregados.")

        # 2. Executar a coleta no Pantheon
        new_data = scraper.run(existing_urls=titles_set)
        print(f"\nFinalizado! Encontradas {len(new_data)} novas publicações no Pantheon.")

        # 3. Salvar no Banco
        if new_data:
            # Obter/Criar Universidade UFRJ
            uni = crud.get_or_create_university(db, name="UFRJ", region="Sudeste")
            
            # Obter/Criar PPG (IPPUR)
            ppg = crud.get_or_create_ppg(db, name=scraper.ppg_name, university_id=uni.id)
            
            count = 0
            for item in new_data:
                if not item or not item.get("titulo"):
                    print("  ⚠️ Pulando registro inválido/vazio.")
                    continue
                
                print(f"Salvando: {item['titulo'][:60]}...")
                crud.create_publication(db, item, ppg.id)
                count += 1
            
            db.commit()
            print(f"\nSucesso! {count} registros do Pantheon foram integrados ao banco de dados.")
        else:
            print("Nenhum registro novo para integrar.")

    except Exception as e:
        print(f"Erro durante o processo: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    collect_pantheon_to_db()
