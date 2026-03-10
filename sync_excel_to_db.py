import sqlite3
import pandas as pd
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DB_PATH = 'academic_data.db'
EXCEL_PATH = 'Informações PPGs.xlsx'

def sync_data():
    if not os.path.exists(EXCEL_PATH):
        logger.error(f"Excel file not found at {EXCEL_PATH}")
        return

    logger.info("Loading Excel data...")
    df = pd.read_excel(EXCEL_PATH)
    df = df.where(pd.notnull(df), None)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Ensure all columns exist (safety migration)
    columns_to_add = {
        'sigla': 'VARCHAR',
        'nota_capes': 'VARCHAR',
        'ano_criacao': 'VARCHAR',
        'oferta': 'VARCHAR',
        'area_concentracao': 'VARCHAR',
        'linhas_pesquisa': 'TEXT',
        'nota_2021_2024': 'VARCHAR',
        'nota_2025_2028': 'VARCHAR'
    }
    
    cursor.execute("PRAGMA table_info(ppgs)")
    existing_cols = [col[1] for col in cursor.fetchall()]
    
    for col, tip in columns_to_add.items():
        if col not in existing_cols:
            try:
                logger.info(f"Adding missing column {col} to ppgs...")
                cursor.execute(f"ALTER TABLE ppgs ADD COLUMN {col} {tip}")
            except Exception as e:
                logger.error(f"Error adding column {col}: {e}")

    updated = 0
    not_found = 0
    
    for _, row in df.iterrows():
        ies_acronym = str(row['IES2']).strip()
        ppg_name = str(row['Programa2']).strip()
        
        # Exact match attempt
        cursor.execute("""
            SELECT p.id FROM ppgs p 
            JOIN universities u ON p.university_id = u.id 
            WHERE (u.acronym = ? OR u.name = ?) AND p.nome_programa = ?
        """, (ies_acronym, ies_acronym, ppg_name))
        
        res = cursor.fetchone()
        if not res:
            # Try fuzzy or partial match if needed, but let's stick to exact first as per sample logic
            not_found += 1
            logger.warning(f"PPG not found in DB: {ies_acronym} - {ppg_name}")
            continue
            
        ppg_id = res[0]
        
        # Prepare data
        sigla = row['Sigla2']
        nota_2025 = str(row['Nota Parcial 2025 (Avaliação Quadrienal CAPES)']).strip() if row['Nota Parcial 2025 (Avaliação Quadrienal CAPES)'] else None
        ano = str(row['Ano de Criação']).strip() if row['Ano de Criação'] else None
        oferta = row['Oferta']
        area = row['Área de Concentração']
        linhas = row['Linhas de Pesquisa']
        
        # Update
        cursor.execute("""
            UPDATE ppgs SET 
                sigla = ?,
                nota_2025_2028 = ?,
                ano_criacao = ?,
                oferta = ?,
                area_concentracao = ?,
                linhas_pesquisa = ?
            WHERE id = ?
        """, (sigla, nota_2025, ano, oferta, area, linhas, ppg_id))
        updated += 1
        
    conn.commit()
    conn.close()
    
    logger.info(f"Sync finished. Updated: {updated}, Not found in DB: {not_found}")

if __name__ == "__main__":
    sync_data()
