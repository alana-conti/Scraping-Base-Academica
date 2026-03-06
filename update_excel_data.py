import pandas as pd
import os

file_path = 'Informações PPGs.xlsx'

if not os.path.exists(file_path):
    print(f"Erro: Arquivo {file_path} não encontrado.")
    exit(1)

try:
    print(f"Lendo {file_path}...")
    df = pd.read_excel(file_path)
    
    modified = False

    # Função auxiliar para substituição condicional por IES em uma coluna específica
    def apply_ies_replacements(df, ies_name, column, replacements):
        mask = df['IES2'].astype(str).str.strip().str.upper() == ies_name.upper()
        if mask.any():
            def replace_in_val(val):
                if not isinstance(val, str):
                    return val
                new_val = val
                for old, new in replacements.items():
                    if old in new_val:
                        new_val = new_val.replace(old, new)
                return new_val
            
            df.loc[mask, column] = df.loc[mask, column].apply(replace_in_val)
            print(f"Ajustes para {ies_name} na coluna '{column}' aplicados.")
            return True
        return False

    # 1. Ajuste FURB: DINAMICAS -> DINÂMICAS nas Linhas de Pesquisa
    if apply_ies_replacements(df, 'FURB', 'Linhas de Pesquisa', {
        'DINAMICAS SOCIOECONOMICAS NO TERRITORIO': 'DINÂMICAS SOCIOECONOMICAS NO TERRITORIO'
    }):
        modified = True

    # 2. Ajuste UNISC: Remover sufixos - L1, - L2, - L3 nas Linhas de Pesquisa
    if apply_ies_replacements(df, 'UNISC', 'Linhas de Pesquisa', {
        'ORGANIZAÇÕES, MERCADO E DESENVOLVIMENTO - L3': 'ORGANIZAÇÕES, MERCADO E DESENVOLVIMENTO',
        'TERRITÓRIO, PLANEJAMENTO E SUSTENTABILIDADE - L1': 'TERRITÓRIO, PLANEJAMENTO E SUSTENTABILIDADE',
        'ESTADO, INSTITUIÇÕES E DEMOCRACIA - L2': 'ESTADO, INSTITUIÇÕES E DEMOCRACIA'
    }):
        modified = True

    # 3. Ajuste UFT: Remover numeradores '1 ' e '2 ' nas Linhas de Pesquisa
    if apply_ies_replacements(df, 'UFT', 'Linhas de Pesquisa', {
        '1 SOCIEDADE, POLITICAS PUBLICAS E DESENVOLVIMENTO REGIONAL': 'SOCIEDADE, POLITICAS PUBLICAS E DESENVOLVIMENTO REGIONAL',
        '2 ECONOMIA, PLANEJAMENTO E DESENVOLVIMENTO REGIONAL': 'ECONOMIA, PLANEJAMENTO E DESENVOLVIMENTO REGIONAL'
    }):
        modified = True

    # 4. Ajuste Global: Corrigir erro de digitação na Modalidade (Mestado -> Mestrado) na coluna Oferta
    if df['Oferta'].astype(str).str.contains('Mestado').any():
        df['Oferta'] = df['Oferta'].astype(str).str.replace('Mestado', 'Mestrado', regex=False)
        modified = True
        print("Ajuste global de Modalidade aplicado (Mestado -> Mestrado).")

    if modified:
        df.to_excel(file_path, index=False)
        print(f"Arquivo {file_path} atualizado e salvo com sucesso.")
    else:
        print("Nenhuma alteração necessária.")

except Exception as e:
    print(f"Erro ao processar o arquivo: {e}")
