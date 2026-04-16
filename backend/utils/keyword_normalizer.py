import re
import json
import os
from collections import Counter

class KeywordNormalizer:
    def __init__(self, mapping_path=None):
        self.mapping = {}
        if not mapping_path:
            # Tenta encontrar o arquivo no mesmo diretório do script
            mapping_path = os.path.join(os.path.dirname(__file__), 'keyword_mapping.json')
            
        if os.path.exists(mapping_path):
            try:
                with open(mapping_path, 'r', encoding='utf-8') as f:
                    self.mapping = json.load(f)
            except Exception as e:
                print(f"Erro ao carregar mapa de palavras-chave: {e}")

                
        # Regras de singularização (Simplificadas para PT-BR)
        self.plural_rules = [
            (r'([lmnrsz])es$', r'\1'), # professores -> professor, meses -> mes
            (r'ões$', 'ão'),
            (r'ães$', 'ão'),
            (r'ãos$', 'ão'),
            (r'eis$', 'el'),
            (r'ais$', 'al'),
            (r'ois$', 'ol'),
            (r'uis$', 'ul'),
            (r'ns$', 'm'),
            (r'([aeiou])s$', r'\1'),
        ]


    def _apply_singular(self, word):
        if len(word) <= 3: return word
        for plural, singular in self.plural_rules:
            if re.search(plural, word):
                return re.sub(plural, singular, word)
        return word

    def basic_normalize(self, text):
        if not text: return ""
        
        # 0. Remoção de sufixos de catálogo (ex: -- teses, -- dissertações)
        text = re.split(r'\s*--\s*', text)[0]

        # Lowercase and clean

        text = " ".join(text.lower().split())
        text = text.replace('"', '').replace("'", "")
        
        # Singularize each word (except very short ones or specific connectors)
        words = text.split()
        normalized_words = []
        for w in words:
            if w in ['de', 'do', 'da', 'os', 'as', 'dos', 'das', 'e', 'em', 'para']:
                normalized_words.append(w)
            else:
                normalized_words.append(self._apply_singular(w))
        
        return " ".join(normalized_words)

    def get_canonical_order(self, text):
        # Para lidar com "planejamento urbano" vs "urbano planejamento"
        words = text.split()
        # Remove conectores para a chave de comparação
        clean_words = [w for w in words if w not in ['de', 'do', 'da', 'e', 'o', 'a']]
        return " ".join(sorted(clean_words))

    def normalize(self, text):
        if not text: return ""
        
        # 1. Limpeza básica

        text = self.basic_normalize(text)
        
        # 2. Verificar mapping manual/pré-calculado
        if text in self.mapping:
            return self.mapping[text]
            
        return text

def generate_mapping(all_keywords_with_freq):
    """
    Gera um mapa de normalização baseado na frequência e regras solicitadas.
    all_keywords_with_freq: list of (kw, freq)
    """
    normalizer = KeywordNormalizer()
    temp_map = {} # key: normalized_base -> value: (original_text, total_freq)
    
    # 1. Primeira passada: Agrupar por singularização e ordem de termos
    groups = {} # key: canonical_sorted_base -> list of (original, freq)
    
    for kw, freq in all_keywords_with_freq:
        # Singulariza e limpa
        base = normalizer.basic_normalize(kw)
        # Cria chave canônica (ordem das palavras)
        key = normalizer.get_canonical_order(base)
        
        if key not in groups:
            groups[key] = []
        groups[key].append((kw, freq, base))
        
    final_mapping = {}
    
    for key, items in groups.items():
        # Encontra a forma "base" mais frequente dentro do grupo
        # Ex: "políticas públicas" (100) e "política pública" (20) 
        # Ambas viram "política pública" (base singularizada)
        
        # Soma frequências por forma base singularizada
        base_counts = Counter()
        original_repr = {} # base -> a forma original mais bonita/frequente para representar
        
        for orig, freq, base in items:
            base_counts[base] += freq
            if base not in original_repr or freq > original_repr[base][1]:
                original_repr[base] = (orig, freq)
        
        # A forma base vencedora é a que tem mais ocorrências totais
        winner_base = base_counts.most_common(1)[0][0]
        
        # Mapeia todos do grupo para o vencedor
        for orig, freq, base in items:
            final_mapping[base] = winner_base
            # Também mapeia a forma original bruta (sem singularizar ainda) caso necessário
            # Mas o normalizer aplica basic_normalize antes de checar o map.
            
    # Adicionar correções manuais óbvias e siglas
    manual_fixes = {
        "gestao": "gestão",
        "desenvolviemnto": "desenvolvimento",
        "sustentabilidade": "sustentabilidade",
        "planejamento": "planejamento",
        "ifrs": "instituto federal do rio grande do sul", # Exemplo
        "ufrj": "universidade federal do rio de janeiro",
    }
    
    for k, v in manual_fixes.items():
        final_mapping[k] = v
        
    return final_mapping

if __name__ == "__main__":
    # Teste rápido
    normalizer = KeywordNormalizer()
    print(f"Políticas Públicas -> {normalizer.normalize('Políticas Públicas')}")
    print(f"Gestao -> {normalizer.normalize('gestao')}")
