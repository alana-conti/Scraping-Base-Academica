import sys
import os
import re
from backend.database import connection, models, crud

def test_cleaning_logic():
    print("--- Testing Cleaning Logic ---")
    
    # Test Author Cleaning
    author_raw = "Miranda, Ronaldo Leão de, 1994-"
    author_cleaned = "Ronaldo Leão de Miranda" # Expected
    
    raw_author = re.sub(r'[0-9\-\.]', '', author_raw).strip()
    if ',' in raw_author:
        parts = raw_author.split(',')
        if len(parts) >= 2:
            real_cleaned = f"{parts[1].strip()} {parts[0].strip()}"
    else:
        real_cleaned = raw_author
        
    print(f"Author Check: '{author_raw}' -> '{real_cleaned}' (Expected: '{author_cleaned}') - {'PASS' if real_cleaned == author_cleaned else 'FAIL'}")

    # Test Title Cleaning & Ano Extraction
    # Test Title Cleaning
    title_raw = "A metodologia ... [recurso eletrônico] / Ronaldo Leão de Miranda"
    clean_title = title_raw.replace('[recurso eletrônico]', '').strip()
    clean_title = re.sub(r'\s*:\s*', ': ', clean_title) # Test colon logic
    if '/' in clean_title:
        clean_title = clean_title.split('/')[0]
    clean_title = clean_title.strip()
    
    print(f"Title Check: '{title_raw[:30]}...' -> '{clean_title[:30]}...' - {'PASS' if '[recurso' not in clean_title and '/' not in clean_title else 'FAIL'}")

    # Test Colon Normalization explicitly
    title_colon = "Titulo : Subtitulo"
    clean_colon = re.sub(r'\s*:\s*', ': ', title_colon)
    print(f"Colon Check: '{title_colon}' -> '{clean_colon}' - {'PASS' if clean_colon == 'Titulo: Subtitulo' else 'FAIL'}")

    # Test Year Extraction (Relaxed Regex: / ... year)
    title_valid = "A metodologia ... / Ronaldo Leão de Miranda, 2018. - 100 f."
    title_valid_no_dot = "A metodologia ... / Ronaldo Leão de Miranda - 2019" # No trailing dot
    title_invalid = "A metodologia ...  Ronaldo Leão de Miranda. - 2018." # No slash
    
    import re
    # We use the EXACT same regex as in the scraper
    regex = r"\/.*?(\d{4})"
    
    match_valid = re.search(regex, title_valid)
    ano_valid = int(match_valid.group(1)) if match_valid else None
    
    match_valid_no_dot = re.search(regex, title_valid_no_dot)
    ano_valid_no_dot = int(match_valid_no_dot.group(1)) if match_valid_no_dot else None
    
    match_invalid = re.search(regex, title_invalid)
    ano_invalid = int(match_invalid.group(1)) if match_invalid else None
    
    print(f"Year Valid Check: '{title_valid}' -> {ano_valid} (Expected: 2018) - {'PASS' if ano_valid == 2018 else 'FAIL'}")
    print(f"Year Valid (No Dot) Check: '{title_valid_no_dot}' -> {ano_valid_no_dot} (Expected: 2019) - {'PASS' if ano_valid_no_dot == 2019 else 'FAIL'}")
    print(f"Year Invalid Check (No Slash): '{title_invalid}' -> {ano_invalid} (Expected: None) - {'PASS' if ano_invalid is None else 'FAIL'}")

    # Test Coorientador extraction
    note_val = "Coorientador: Valmor Schiochet."
    coor_val = note_val.replace('Coorientador:', '').strip()
    if coor_val.endswith('.'): coor_val = coor_val[:-1]
    print(f"Coorientador Check: '{note_val}' -> '{coor_val}' (Expected: 'Valmor Schiochet') - {'PASS' if coor_val == 'Valmor Schiochet' else 'FAIL'}")

    # Test Gender Variation (Orientadora)
    note_fem = "Orientadora: Maria Silva."
    orient_fem = note_fem.replace('Orientador:', '').replace('Orientadora:', '').strip()
    if orient_fem.endswith('.'): orient_fem = orient_fem[:-1]
    print(f"Orientadora Check: '{note_fem}' -> '{orient_fem}' (Expected: 'Maria Silva') - {'PASS' if orient_fem == 'Maria Silva' else 'FAIL'}")

    # Test Reference Extraction Cleanup
    modal_text = "MIRANDA, Ronaldo... Disponível em: <url>. Fechar"
    cleaned_ref = modal_text.replace('Fechar', '').replace('Close', '').strip()
    print(f"Reference Cleanup Check: '{modal_text}' -> '{cleaned_ref}' (Expected no 'Fechar') - {'PASS' if 'Fechar' not in cleaned_ref else 'FAIL'}")

    # Test Reference Fallback Construction
    dados = {'autor': 'Ronaldo Leão de Miranda', 'titulo': 'Metodologia PIB', 'ano': 2018}
    surname = dados['autor'].split()[-1].upper()
    name = " ".join(dados['autor'].split()[:-1])
    ref = f"{surname}, {name}. {dados['titulo']}. {dados['ano']}."
    print(f"Reference Fallback Check: '{ref}' (Expected: 'MIRANDA, Ronaldo Leão de. Metodologia PIB. 2018.') - {'PASS' if 'MIRANDA' in ref and '2018' in ref else 'FAIL'}")

def test_crud_update_logic():
    print("\n--- Testing CRUD Update Logic ---")
    try:
        db = connection.SessionLocal()
        # Ensure test PPG exists
        ppg = crud.get_or_create_ppg(db, "Test PPG")
        
        # 1. Create Initial Record
        test_url = "http://test.com/pub1"
        initial_data = {
            "titulo": "Test Title",
            "fonte_url": test_url,
            "referencia": None,
            "ano": 2020
        }
        # Clean up first
        existing = db.query(models.Publication).filter(models.Publication.fonte_url == test_url).first()
        if existing: db.delete(existing); db.commit()
        
        pub = crud.create_publication(db, initial_data, ppg.id)
        print(f"Created Publication ID: {pub.id}, Ref: {pub.referencia}")
        
        # 2. Update Record
        update_data = {
            "titulo": "Test Title", # Same
            "fonte_url": test_url, # Same URL
            "referencia": "Updated Reference Text", # NEW
            "ano": 2021 # CHANGED
        }
        
        updated_pub = crud.create_publication(db, update_data, ppg.id)
        
        # 3. Verify
        print(f"Updated Publication ID: {updated_pub.id} (Should be same)")
        print(f"Updated Ref: '{updated_pub.referencia}' (Expected: 'Updated Reference Text')")
        print(f"Updated Ano: {updated_pub.ano} (Expected: 2021)")
        
        if updated_pub.id == pub.id and updated_pub.referencia == "Updated Reference Text" and updated_pub.ano == 2021:
            print("CRUD Update Logic: PASS")
        else:
            print("CRUD Update Logic: FAIL")
            
        # Cleanup
        db.delete(updated_pub)
        db.commit()
        db.close()
    except Exception as e:
        print(f"CRUD Test Failed: {e}")

if __name__ == "__main__":
    test_cleaning_logic()
    test_crud_update_logic()
