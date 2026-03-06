import pandas as pd
import os

file_path = 'Informações PPGs.xlsx'

if not os.path.exists(file_path):
    print(f"Erro: Arquivo {file_path} não encontrado.")
    exit(1)

try:
    print(f"Lendo {file_path}...")
    df = pd.read_excel(file_path)
    
    # Substituir DINAMICAS por DINÂMICAS nas Linhas de Pesquisa da FURB
    target_ies = 'FURB'
    old_text = 'DINAMICAS SOCIOECONOMICAS NO TERRITORIO'
    new_text = 'DINÂMICAS SOCIOECONOMICAS NO TERRITORIO'
    
    modified = False
    
    # Filtra as linhas da FURB e faz a substituição na coluna Linhas de Pesquisa
    mask = df['IES2'].str.strip().str.upper() == target_ies.upper()
    
    if mask.any():
        print(f"Encontrados {mask.sum()} registros da {target_ies}.")
        # Usamos apply para garantir que tratamos strings e possíveis NaNs
        def replace_text(val):
            if isinstance(val, str) and old_text in val:
                return val.replace(old_text, new_text)
            return val
            
        df.loc[mask, 'Linhas de Pesquisa'] = df.loc[mask, 'Linhas de Pesquisa'].apply(replace_text)
        modified = True
        print(f"Substituição realizada com sucesso para {target_ies}.")
    else:
        print(f"IES {target_ies} não encontrada no arquivo.")

    if modified:
        df.to_excel(file_path, index=False)
        print(f"Arquivo {file_path} atualizado e salvo.")
    else:
        print("Nenhuma alteração necessária.")

except Exception as e:
    print(f"Erro ao processar o arquivo: {e}")
