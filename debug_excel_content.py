import pandas as pd
import os

file_path = 'Informações PPGs.xlsx'

if not os.path.exists(file_path):
    print(f"Erro: Arquivo {file_path} não encontrado.")
    exit(1)

try:
    df = pd.read_excel(file_path)
    print("--- CONTEÚDO DO EXCEL (IES2 e Programa2) ---")
    # Mostrar os primeiros 50 para debug
    for idx, row in df.iterrows():
        ies = str(row['IES2']).strip().upper()
        prog = str(row['Programa2']).strip().upper()
        print(f"Index {idx}: IES='{ies}' | Programa='{prog}'")
except Exception as e:
    print(f"Erro: {e}")
