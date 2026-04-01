import os
import re
import pdfplumber
from tqdm import tqdm
from backend.database.connection import SessionLocal
from backend.database import models

def process_pdfs():
    db = SessionLocal()
    try:
        # Pega todas as publicações da UNIJUÍ com PDF local
        pubs = db.query(models.Publication).join(models.PPG).join(models.University).filter(
            models.University.name == 'UNIJUÍ',
            models.Publication.caminho_local != None
        ).all()
        
        updates_count = 0
        already_correct_count = 0
        not_found_count = 0

        for pub in tqdm(pubs, desc="Verificando PDFs Unijuí"):
            if not os.path.exists(pub.caminho_local):
                continue
                
            try:
                with pdfplumber.open(pub.caminho_local) as pdf:
                    found_year = None
                    found_type = None
                    
                    for idx, page in enumerate(pdf.pages[:5]):
                        text = page.extract_text()
                        if not text:
                            continue
                            
                        # Limpa quebras de linha e espaço extra
                        lines = [line.strip() for line in text.split('\n') if line.strip()]
                        
                        # Procura o ano nas últimas 15 linhas (pode ter mais espaçamento na capa)
                        if not found_year:
                            for line in reversed(lines[-15:]):
                                # Regex mais flexível: encontra ano com 4 dígitos cercado de limites de palavra
                                match = re.search(r'\b(199\d|20[0-3]\d)\b', line)
                                if match:
                                    y = int(match.group(1))
                                    found_year = y
                                    break
                                        
                        # Procura o tipo (Tese/Dissertação) em todo o texto da página
                        if not found_type:
                            text_lower = text.lower()
                            if "tese apresentada" in text_lower or "tese (doutorado)" in text_lower or "tese de doutorado" in text_lower:
                                found_type = "Tese"
                            elif "dissertação apresentada" in text_lower or "dissertação (mestrado)" in text_lower or "dissertação de mestrado" in text_lower:
                                found_type = "Dissertação"
                            else:
                                if "dissertação" in text_lower and "tese" not in text_lower:
                                    found_type = "Dissertação"
                                elif "tese" in text_lower and "dissertação" not in text_lower:
                                    found_type = "Tese"
                                    
                        # Se já encontrou os dois, não precisa olhar mais as outras páginas
                        if found_year and found_type:
                            break
                            
                    changed = False
                    
                    if found_year and pub.ano != found_year:
                        print(f"\n[ID: {pub.id}] Alterando ano -> BD: {pub.ano} | PDF: {found_year}")
                        pub.ano = found_year
                        if pub.referencia:
                            pub.referencia = re.sub(r'\d{4}(?=\.?\s*$)', str(found_year), pub.referencia)
                        changed = True
                        
                    if found_type:
                        current_type = pub.tipo_documento or ""
                        if current_type.lower() != found_type.lower():
                            print(f"\n[ID: {pub.id}] Alterando tipo -> BD: '{current_type}' | PDF: '{found_type}'")
                            pub.tipo_documento = found_type
                            changed = True
                            
                    if changed:
                        updates_count += 1
                        db.commit()
                    elif found_year and found_type:
                        already_correct_count += 1
                    else:
                        not_found_count += 1
                        
            except Exception as e:
                print(f"Erro ao analisar o PDF '{pub.caminho_local}': {e}")
                
        print(f"\nProcesso concluído!")
        print(f"- Atualizados: {updates_count}")
        print(f"- Já estavam corretos: {already_correct_count}")
        print(f"- Informação não encontrada nas 5 primeiras págs: {not_found_count}")
                
    except Exception as e:
        print(f"Erro geral: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    process_pdfs()
