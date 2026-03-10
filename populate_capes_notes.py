import sqlite3
import pandas as pd
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DB_PATH = 'academic_data.db'
EXCEL_PATH = 'Informações PPGs.xlsx'

# Mapeamento de Notas 2025 fornecido anteriormente no código (extraído do crud.py antigo)
GRADES_2025_MAP = {
    ("UNIOESTE", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E AGRONEGÓCIO"): "6",
    ("UNISC", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "6",
    ("UFRJ", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO URBANO E REGIONAL"): "5",
    ("UFRGS", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO URBANO E REGIONAL"): "5",
    ("UNIJUÍ", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
    ("FURB", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
    ("UFT", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
    ("UCAM", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO REGIONAL E GESTÃO DA CIDADE"): "5",
    ("UTFPR", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
    ("UNIFACS", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E URBANO"): "4",
    ("UNITAU", "PROGRAMA DE PÓS-GRADUAÇÃO EM GESTÃO E DESENVOLVIMENTO REGIONAL"): "4",
    ("UNIVAP", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO URBANO E REGIONAL"): "4",
    ("PUC GOIÁS", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E DIREITO À CIDADE"): "4",
    ("UNC", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "4",
    ("UFRN", "PROGRAMA DE PÓS-GRADUAÇÃO EM ESTUDOS URBANOS E REGIONAIS"): "4",
    ("UNITAU", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO E DESENVOLVIMENTO REGIONAL"): "4",
    ("FACCAT", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "4",
    ("UNIALFA", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "3",
    ("UEPB", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "3",
    ("UEMA", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO SOCIOESPACIAL E REGIONAL"): "3",
    ("UEMS", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E DE SISTEMAS PRODUTIVOS"): "3",
    ("UFF", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL, AMBIENTE E POLÍTICAS PÚBLICAS"): "3",
    ("CEFET-RJ", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E SISTEMAS PRODUTIVOS"): "3",
    ("UFRGS-LITORAL NORTE", "PROGRAMA DE PÓS-GRADUAÇÃO EM DINÂMICAS REGIONAIS E DESENVOLVIMENTO"): "3",
    ("UEMG", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E MEIO AMBIENTE"): "3",
    ("UNIFESSPA", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO E DESENVOLVIMENTO REGIONAL E URBANO NA AMAZÔNIA"): "3",
    ("UFNT", "PROGRAMA DE PÓS-GRADUAÇÃO EM DEMANDAS POPULARES E DINÂMICAS REGIONAIS"): "4" # Ajustado conforme nova planilha que diz 4 para o PPGDIRE (UFNT)
}

def update_ppg_notes():
    df = pd.read_excel(EXCEL_PATH)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    updated_count = 0
    
    for _, row in df.iterrows():
        ies = str(row['IES2']).strip()
        programa = str(row['Programa2']).strip()
        
        # Nota 2025-2028: Vem da planilha (ou do mapa se preferir, mas a planilha parece mais atualizada)
        # Na planilha a coluna é 'Nota Parcial 2025 (Avaliação Quadrienal CAPES)'
        nota_2025 = str(row['Nota Parcial 2025 (Avaliação Quadrienal CAPES)']).strip()
        
        # Nota 2021-2024: Vamos assumir que é a nota ATUAL (nota_capes antiga) se não informada explicitamente
        # Ou podemos tentar inferir. O usuário pediu notas pros dois quadrienios.
        # Vou usar a nota que já estava no banco como sendo a do quadriênio anterior se elas divergirem.
        
        # No entanto, a planilha parece ser a fonte da verdade agora.
        # Se eu não tenho a nota do quadriênio anterior na planilha, vou manter o que está no banco em 'nota_capes'
        
        # Vamos buscar o ppg no banco
        cursor.execute("""
            SELECT p.id, u.acronym, p.nome_programa, p.nota_capes 
            FROM ppgs p 
            JOIN universities u ON p.university_id = u.id 
            WHERE u.acronym = ? AND p.nome_programa = ?
        """, (ies, programa))
        
        res = cursor.fetchone()
        if res:
            ppg_id = res[0]
            nota_atual_no_banco = res[3]
            
            # Nota 2021-2024: Se a nota no banco era diferente da nova, a do banco era a antiga.
            # Se forem iguais, ambas são as mesmas.
            nota_2021 = nota_atual_no_banco if nota_atual_no_banco else nota_2025
            
            cursor.execute("""
                UPDATE ppgs 
                SET nota_2021_2024 = ?, nota_2025_2028 = ?
                WHERE id = ?
            """, (nota_2021, nota_2025, ppg_id))
            updated_count += 1
            
    conn.commit()
    conn.close()
    logger.info(f"Updated {updated_count} PPGs with quadrennial notes.")

if __name__ == "__main__":
    update_ppg_notes()
