import sqlite3
import json
import os
import sys
from collections import Counter

# Adicionar o diretório atual ao path para importar o normalizador
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from backend.utils.keyword_normalizer import KeywordNormalizer

DB_PATH = "academic_data.db"
MAPPING_FILE = "backend/utils/keyword_mapping.json"

def run_mapping_generation():
    if not os.path.exists(DB_PATH):
        print(f"Erro: Banco de dados não encontrado em {DB_PATH}")
        return

    print(f"Analisando frequências para gerar mapa de normalização...")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT palavras_chave FROM publications WHERE palavras_chave IS NOT NULL AND palavras_chave != ''")
    rows = cursor.fetchall()
    
    # 1. Contar frequências brutas (apenas limpeza básica)
    raw_counts = Counter()
    normalizer = KeywordNormalizer()
    
    for (kw_str,) in rows:
        if kw_str:
            # Dividir e limpar minimamente
            keywords = [k.strip().lower() for k in kw_str.split(';') if k.strip()]
            for k in keywords:
                if len(k) > 2:
                    raw_counts[k] += 1
    
    print(f"Encontradas {len(raw_counts)} formas brutas.")
    
    # 2. Agrupar por forma normalizada (singular + ordem canônica)
    groups = {} # key: canonical_base -> list of (original_text, frequency)
    
    for kw, freq in raw_counts.items():
        base = normalizer.basic_normalize(kw)
        canonical_key = normalizer.get_canonical_order(base)
        
        if canonical_key not in groups:
            groups[canonical_key] = []
        groups[canonical_key].append((kw, freq, base))
        
    # 3. Para cada grupo, decidir a forma vencedora (a mais frequente OU a que já está singularizada)
    final_mapping = {}
    
    for key, items in groups.items():
        # Calcular frequência total do grupo
        total_group_freq = sum(f for o, f, b in items)
        
        # Encontrar a forma base (singularizada) mais freqüente como alvo
        base_freqs = Counter()
        for o, f, b in items:
            base_freqs[b] += f
            
        winner_base = base_freqs.most_common(1)[0][0]
        
        # Mapear todas as formas originais para este vencedor
        for original, freq, base in items:
            if original != winner_base:
                final_mapping[original] = winner_base
            # Também mapear a base singularizada se for diferente do winner (raro)
            if base != winner_base:
                final_mapping[base] = winner_base

    # 4. Adicionar correções manuais baseadas no pedido do usuário
    # Se houver termos específicos, podemos forçar aqui
    manual_overrides = {
        "gestao": "gestão",
        "desenvolviemnto": "desenvolvimento",
        "sustentabilidade": "sustentabilidade",
        # Adicionar mais se necessário
    }
    
    for k, v in manual_overrides.items():
        final_mapping[k] = v

    # Garantir que o diretório existe
    os.makedirs(os.path.dirname(MAPPING_FILE), exist_ok=True)
    
    with open(MAPPING_FILE, 'w', encoding='utf-8') as f:
        json.dump(final_mapping, f, ensure_ascii=False, indent=2)
        
    print(f"Mapa gerado com {len(final_mapping)} entradas em {MAPPING_FILE}")
    conn.close()

if __name__ == "__main__":
    run_mapping_generation()
