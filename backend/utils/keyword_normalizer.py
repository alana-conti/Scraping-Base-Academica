import re
import json
import os
import time
from collections import Counter

MAPPING_CHECK_INTERVAL = 2.0  # s entre conferências do mtime do keyword_mapping.json
MAX_NORMALIZE_CACHE = 200_000  # limite do memo de normalize()

class KeywordNormalizer:
    def __init__(self, mapping_path=None):
        self.mapping = {}
        self._last_mapping_timestamp = 0
        self._last_mapping_check = 0.0
        # Memo de normalize(text) -> resultado; invalidado quando o mapa muda no disco
        self._normalize_cache = {}

        # Se mapping_path for None, tenta carregar o padrão.
        if mapping_path is None:
            self.mapping_path = os.path.join(os.path.dirname(__file__), 'keyword_mapping.json')
        else:
            self.mapping_path = mapping_path

        self._init_rules()
        self.reload_mapping()

    def reload_mapping(self):
        """Carrega ou recarrega o mapeamento do disco se o arquivo tiver mudado."""
        self._last_mapping_check = time.monotonic()
        if self.mapping_path and os.path.exists(self.mapping_path):
            try:
                current_timestamp = os.path.getmtime(self.mapping_path)
                if current_timestamp > self._last_mapping_timestamp:
                    with open(self.mapping_path, 'r', encoding='utf-8') as f:
                        self.mapping = json.load(f)
                    self._last_mapping_timestamp = current_timestamp
                    self._normalize_cache = {}
            except Exception as e:
                print(f"Erro ao carregar mapa de palavras-chave: {e}")

    def _init_rules(self):
        """Regras estáticas (exceções, siglas, frases protegidas); carregadas uma vez."""
        # Palavras que terminam com padrões de plural mas são singulares ou nomes próprios
        self.suffix_exceptions = {
            'cais', 'lápis', 'pires', 'tênis', 'atlas', 'pires', 'oásis', 'fezes',
            'ourives', 'pires', 'antenas', 'processos', 'causa', 'anais'
        }
        
        # Palavras terminadas em 's' natural (Etapa B)
        self.s_exceptions = {
            'cais', 'lápis', 'vírus', 'tênis', 'atlas', 'pires', 'oásis', 'cais',
            'afrodiaspóricos', 'bônus', 'ônibus', 'status', 'ifrs', 'pós', 'mês', 'país', 'atrás', 'português',
            'inglês', 'francês', 'camponês', 'burguês', 'análise', 'síntese', 'crise', 'ênfase', 'hipótese', 'tese', 'exegese',
            'pelotas', 'palmas', 'goiás', 'minas gerais', 'manaus', 'alagoinhas', 'imperatriz', 'lages', 'viçosa', 'vassouras',
            'buenos aires', 'estados unidos', 'meio de estados', 'o d s', 'ods', 'cnods', 'pobreza e desigualdade',
            'as águas', 'das águas', 'dos solos', 'angra dos reis', 'estados', 'gerações', 'municípios', 'agentes',
            'atores locais', 'agricultores', 'colonos', 'canoas', 'campos', 'carajás', 'canoinhas', 'habitações',
            'silveiras', 'dianópolis', 'sete quedas', 'são luís', 'venâncio aires', 'campos dos goytacazes', 'petrobras',
            'canudos', 'lauro de freitas', 'políticas', 'coredes', 'habitus', 'royalties', 'direitos', 'haitianos', 
            'tocantins', 'zeis', 'gestores', 'jardins', 'campus'
        }
        
        # Palavras protegidas de singularização agressiva (terminadas em 'res' mas o singular termina em 're')
        self.res_exceptions = {
            'desastre', 'mestre', 'silvestre', 'semestre', 'trimestre', 'bimestre', 'terrestre'
        }

        # Siglas para formatação de display
        self.acronyms = {
            'pronaf', 'capes', 'ufrj', 'ibge', 'sus', 'ipea', 'cnpq', 'fapesp', 'unigru', 'ufrgs', 'usp', 'unesp', 'unicamp',
            'sig', 'ti', 'itg', 'itcl', 'itcd', 'iptu', 'ipva', 'icms', 'iss', 'pge', 'pndu', 'pdu', 'ppg', 'ies'
        }

        # Frases protegidas de singularização (Etapa B)
        self.protected_phrases = {
            'movimento dos trabalhadores rurais sem terra', 'slow cities', 'pequenos municípios', 'ecossocioeconomias das organizações',
            'objetivos de desenvolvimento sustentável', 'objetivos do desenvolvimento sustentável', 'comissão nacional para os objetivos de desenvolvimento sustentável',
            'comunidades quilombolas', 'sementes crioulas', 'territórios contestados', 'colônias de imigrantes germânicos',
            'movimentos de massa', 'arranjos associativos territoriais', 'desigualdades regionais', 'povos e comunidades tradicionais',
            'povos indígenas', 'relações de gênero', 'indicadores de desenvolvimento', 'não-humanos', 'objetivos de desenvolvimento do milênio',
            'governança das águas', 'sistemas complexos', 'atores locais', 'gestão de conflitos', 'implementação de políticas públicas',
            'diferenças regionais', 'meios de vida', 'relações de poder', 'instituições comunitárias', 'redes de cooperação',
            'sistemas agroflorestais', 'praças públicas', 'estudos culturais', 'organizações da sociedade civil', 'círculos de cooperação',
            'ciências ambientais', 'camponeses', 'parques nacionais',
            'redes de sociabilidade', 'produção de alimentos', 'cadeias curtas', 'cidades gêmeas', 'ações conjuntas', 'redes sociais',
            'ciências sociais aplicadas', 'programas de pós-graduação', 'cidades inteligentes', 'equipamentos comunitários',
            'relações interorganizacionais', 'cursos de licenciatura', 'educação em solos', 'redes sociotécnicas', 'vazios urbanos',
            'cidades inteligentes e sustentáveis', 'institutos federais', 'análise de redes sociais', 'percepção dos usuários',
            'rede global cidades e comunidades amigáveis à pessoa idosa', 'feiras livres', 'relações sociais', 'municípios de pequeno porte',
            'conflitos agrários', 'espaços verdes urbanos', 'princípios cooperativistas', 'barreiras à inovação', 'contratações públicas',
            'contas governamentais', 'tribunal de contas', 'dados em painel', 'polos de crescimento', 'análise envoltória de dados',
            'suas', 'hortas urbanas', 'transformações socioespaciais', 'áreas rurais', 'resíduos sólidos urbanos', 'royalties do petróleo',
            'relações internacionais', 'microfinanças', 'cidades digitais', 'gestão de cidades', 'classes sociais', 'smart cities',
            'estradas rurais', 'características socioeconômicas', 'economia dos custos de transação', 'mínimos quadrados ordinários',
            'acidentes de trânsito', 'despesas públicas', 'resíduos urbanos', 'mercado de terras', 'incubadoras', 'dejetos suínos',
            'cooperativas agropecuárias', 'gestão de custos', 'cidades interioranas de porte médio', 'canais de distribuição',
            'microrregiões paranaenses', 'empreendimentos econômicos solidários', 'territorialidades específicas', 'grandes projetos',
            'política nacional de resíduos sólidos', 'bibliotecas comunitárias', 'programa mulheres mil', 'gestão de resíduos sólidos',
            'práticas sustentáveis', 'dimensões da sustentabilidade', 'loteamentos fechados', 'finanças solidárias', 'serventias extrajudiciais',
            'conselhos gestores', 'grandes projetos de investimento', 'estudos configuracionais', 'grandes projetos urbanos',
            'autômatos celulares', 'sistemas configuracionais urbanos', 'práticas urbanas insurgentes', 'redes espaciais urbanas',
            'modelos configuracionais urbanos', 'modelos configuracionais', 'estudos configuracionais urbanos', 'movimento de pedestres',
            'modelos espaciais', 'edifícios altos', 'paradigma das novas mobilidades', 'conjuntos habitacionais', 'equipamentos sociais urbanos',
            'cooperativas habitacionais', 'sistemas configuracionais', 'atores político-territoriais', 'escalas de poder',
            'zonas urbanas', 'práticas espaciais', 'instrumentos da política urbana', 'conjuntos residenciais', 'máquinas e implementos agrícolas',
            'máquinas agrícolas', 'práticas de gestão', 'gestão de pessoas', 'sistemas de saúde', 'gestão estratégica de pessoas',
            'gestão por competências', 'recursos humanos', 'gestão de recursos humanos', 'competências essenciais',
            'modelagem de equações estruturais', 'condições de trabalho', 'educação de jovens e adultos', 'resolução de conflitos',
            'gestão de resíduos sólidos urbanos', 'arranjos produtivos locais (apls)', 'associação de moradores', 'gestão de resíduos',
            'programas de transferência de renda', 'circuitos curtos de comercialização', 'instrumentos coercitivos',
            'práticas integrativas e complementares', 'habilidades sociais', 'partidos políticos', 'araguaína tocantins',
            'canoas (rs)', 'configuracao urbana - bento goncalves', 'cidades - história', 'são josé dos campos',
            'buenos aires', 'angra dos reis', 'campos dos goytacazes', 'venâncio aires', 'mato grosso do sul',
            'rio grande do sul', 'rio grande do norte', 'minas gerais', 'água potável',
            'áreas públicas', 'canoinhas (sc)', 'bacia de campos', 'região de carajás',
            'rio de janeiro (rj) - planos', 'cidades e vilas - história', 'usina hidrelétrica - aspectos ambientais',
            'habitações - rio de janeiro (rj)', 'habitações populares - brasil', 'habitações populares - rio de janeiro (rj)',
            'cidades e vilas', 'associações de moradores - rio de janeiro (rj)', 'movimentos sociais - nova iguaçu (rj)',
            'organizações não-governamentais'
        }

    def _apply_singular(self, word):
        """
        Etapa B: Singularização Gramatical (Léxica)
        Retorna (palavra_singular, categoria, justificativa)
        """
        if len(word) <= 3: return word, None, None
        
        lower_term = word.lower()

        # 1. Proteção de exceções de "S" natural
        if lower_term in self.s_exceptions:
            return lower_term, None, None

        if lower_term in self.suffix_exceptions:
            return lower_term, None, None

        # Regras de sufixos (Etapa B)
        if lower_term.endswith('ões') or lower_term.endswith('ães'):
            mod = lower_term[:-3] + 'ão'
            return mod, "Singularização", "Flexão de número (ões/ães -> ão)"
        elif lower_term.endswith('ais') and lower_term not in ['cais', 'anais']:
            mod = lower_term[:-3] + 'al'
            return mod, "Singularização", "Flexão de número (ais -> al)"
        elif lower_term.endswith('eis') and lower_term not in ['reis', 'úteis', 'fáceis']:
            mod = lower_term[:-3] + 'el'
            return mod, "Singularização", "Flexão de número (eis -> el)"
        elif lower_term.endswith('ois'):
            mod = lower_term[:-3] + 'ol'
            return mod, "Singularização", "Flexão de número (ois -> ol)"
        elif lower_term.endswith('uis'):
            mod = lower_term[:-3] + 'ul'
            return mod, "Singularização", "Flexão de número (uis -> ul)"
        elif lower_term.endswith('res'):
            # Se termina em 'res', pode ser plural de 'r' (indicador) ou 're' (desastre)
            base_r = lower_term[:-2] # ex: indicadores -> indicador
            base_re = lower_term[:-1] # ex: desastres -> desastre
            
            if any(lower_term.startswith(ex) for ex in self.res_exceptions):
                # Se for um desastre/mestre etc, remove apenas o 's'
                return base_re, "Singularização", "Flexão de número (s final)"
            
            # Caso contrário, remove 'es'
            return base_r, "Singularização", "Flexão de número (res -> r)"
        elif lower_term.endswith('ns'):
            mod = lower_term[:-2] + 'm'
            return mod, "Singularização", "Flexão de número (ns -> m)"
        elif lower_term.endswith('s'):
            # S final após vogal (Etapa B - regra final)
            if len(lower_term) > 3 and lower_term[-2] in 'aeiouáéíóúãõ':
                mod = lower_term[:-1]
                return mod, "Singularização", "Flexão de número (s final)"

        return lower_term, None, None

    def basic_normalize(self, text):
        """
        Etapa A: Limpeza Estrutural (Sintática)
        """
        if not text: return ""
        
        # 1. Correção de Hifenização (Quebras de linha artificiais)
        # Ex: "Blu-\nmenau" ou "Blu- \n menau" -> "Blumenau"
        text = re.sub(r'(\w+)-\s*\n\s*(\w+)', r'\1\2', text)
        
        # 2. Unificação de Separadores (Hierarquia)
        # Converte --, — ou - (com ou sem espaços) para o padrão " - "
        text = text.replace('--', ' - ').replace('—', ' - ')
        text = re.sub(r'\s*-\s*', ' - ', text)
        
        # 2. Case Folding (Interno)
        text = text.lower()
        
        # 3. Remoção de aspas (normais e curvas) e caracteres residuais
        text = text.replace('"', '').replace("'", "")
        text = text.replace('“', '').replace('”', '').replace('‘', '').replace('’', '')
        text = text.replace('«', '').replace('»', '')
        
        # 4. Trim e Normalização de Espaços
        text = " ".join(text.split())
        
        # 5. Remoção de Ruído de Metadados (Ex: "-- Teses", "-- Dissertações")
        # Remove sufixos comuns que indicam o tipo de documento mas não o tema
        text = re.sub(r'\s*-\s*(?:tese|teses|dissertação|dissertações|monografia|estudo)$', '', text)
        
        # 6. Remoção de Siglas Específicas (solicitadas pelo usuário)
        text = re.sub(r'\s*\(ods\)\s*$', '', text)
        text = re.sub(r'\s*\(cnods\)\s*$', '', text)
        
        # 7. Remoção de ponto final
        text = re.sub(r'\.$', '', text)
        
        # 7. Limpeza de hífens residuais (evitar " - - ")
        text = re.sub(r'\s*-\s*-\s*', ' - ', text)
        text = " ".join(text.split())
        
        return text

    def get_canonical_order(self, text):
        """
        Etapa C: Unificação de Ordem (Semântica)
        """
        # Divide por partes (separador hierárquico -)
        parts = [p.strip() for p in text.split('-')]
        
        # Para cada parte, ordena as palavras (exceto conectores)
        ordered_parts = []
        for p in parts:
            words = p.split()
            clean_words = [w for w in words if w not in ['de', 'do', 'da', 'e', 'o', 'a', 'com', 'em', 'para']]
            if clean_words:
                ordered_parts.append(" ".join(sorted(clean_words)))
            else:
                ordered_parts.append(p)
                
        # Mantém a ordem das partes hierárquicas, mas ordena as palavras dentro de cada uma
        # OU ordena as próprias partes? Na etapa C, vamos ordenar as partes também para garantir unificação total.
        return " - ".join(sorted(ordered_parts))

    def format_display(self, text):
        """
        Formata o termo para exibição visual (Proper Case + Siglas)
        """
        if not text: return ""
        
        connectors = {'de', 'do', 'da', 'dos', 'das', 'e', 'em', 'para', 'com', 'o', 'a', 'os', 'as'}
        
        # Divide por partes do separador
        parts = [p.strip() for p in text.split('-')]
        formatted_parts = []
        
        for p in parts:
            words = p.split()
            formatted_words = []
            for i, w in enumerate(words):
                low_w = w.lower()
                if low_w in self.acronyms:
                    formatted_words.append(w.upper())
                elif low_w in connectors and i != 0:
                    formatted_words.append(low_w)
                else:
                    formatted_words.append(w.capitalize())
            formatted_parts.append(" ".join(formatted_words))
            
        return " - ".join(formatted_parts)

    def normalize(self, text, return_info=False):
        """
        Executa o protocolo completo de normalização.
        """
        # Confere o mapa no disco no máximo a cada MAPPING_CHECK_INTERVAL s (era 1 getmtime por palavra)
        if time.monotonic() - self._last_mapping_check >= MAPPING_CHECK_INTERVAL:
            self.reload_mapping()
        if not text: return "" if not return_info else ("", [])

        if not return_info:
            cached = self._normalize_cache.get(text)
            if cached is not None:
                return cached
            result = self._normalize(text)
            if len(self._normalize_cache) >= MAX_NORMALIZE_CACHE:
                self._normalize_cache = {}
            self._normalize_cache[text] = result
            return result
        return self._normalize(text, return_info=True)

    def _normalize(self, text, return_info=False):

        logs = []
        original_raw = text
        
        # 1. Etapa A: Limpeza
        text_clean = self.basic_normalize(text)
        
        # Só loga Limpeza se houver mudança estrutural significativa (além de case folding)
        # Comparamos as versões normalizadas para ignorar apenas o case folding
        if text_clean.lower() != original_raw.lower().replace('--', ' - ').replace('—', ' - ').strip():
             if text_clean != original_raw.lower():
                logs.append({"original": text, "mod": text_clean, "cat": "Limpeza", "just": "Ajuste sintático (separadores/chars)"})
        
        # 2. Etapa B: Singularização
        parts = [p.strip() for p in text_clean.split('-')]
        normalized_parts = []
        
        for part in parts:
            if part in self.protected_phrases:
                normalized_parts.append(part)
                continue
                
            words = part.split()
            normalized_words = []
            for w in words:
                if w in ['de', 'do', 'da', 'os', 'as', 'dos', 'das', 'e', 'em', 'para', 'com']:
                    normalized_words.append(w)
                else:
                    sing_w, cat, just = self._apply_singular(w)
                    if sing_w != w:
                        logs.append({"original": w, "mod": sing_w, "cat": cat, "just": just})
                    normalized_words.append(sing_w)
            normalized_parts.append(" ".join(normalized_words))
            
        text_singular = " - ".join(normalized_parts)
        
        final_text = text_singular.replace(' - ', ' - ') # Garantir espaço único
        
        # 3. Verificar mapping manual/pré-calculado
        if final_text in self.mapping:
            prev = final_text
            final_text = self.mapping[final_text]
            if final_text != prev:
                logs.append({"original": prev, "mod": final_text, "cat": "Padronização", "just": "Mapeamento manual/automático"})
        
        if return_info:
            return final_text, logs
            
        return final_text

def generate_mapping(all_keywords_with_freq):
    """
    Gera um mapa de normalização baseado na frequência e regras do protocolo.
    """
    normalizer = KeywordNormalizer()
    
    # 1. Agrupar por Chave de Comparação (Etapa C)
    groups = {} # key: canonical_sorted_base -> list of (original, freq, basic_normalized)
    
    for kw, freq in all_keywords_with_freq:
        # A. Limpeza e B. Singularização básica
        base = normalizer.normalize(kw)
        # C. Chave Canônica
        key = normalizer.get_canonical_order(base)
        
        if key not in groups:
            groups[key] = []
        groups[key].append({"orig": kw, "freq": freq, "base": base})
        
    final_mapping = {}
    audit_log = [] # List of dicts for the table
    
    for key, items in groups.items():
        # Encontra a forma "base" (singularizada) mais frequente do grupo para ser o representante
        base_counts = Counter()
        for item in items:
            base_counts[item["base"]] += item["freq"]
        
        winner_base = base_counts.most_common(1)[0][0]
        
        # Mapeia todos do grupo para o vencedor
        for item in items:
            if item["base"] != winner_base:
                # Registro de Unificação Semântica
                audit_log.append({
                    "Termo Original": item["base"],
                    "Termo Normalizado": winner_base,
                    "Categoria de Ajuste": "Unificação",
                    "Justificativa": f"Ordem Semântica / Agrupamento (Chave: {key})"
                })
            final_mapping[item["base"]] = winner_base
            
            # Se o original bruto for diferente da base, registra a singularização/limpeza
            # (Isso será feito de forma mais rica no script de geração de mapa)
            
    return final_mapping, audit_log

if __name__ == "__main__":
    # Teste rápido
    normalizer = KeywordNormalizer()
    tests = [
        "Políticas Públicas", 
        "Desastres", 
        "Indicadores", 
        "Planejamento Urbano", 
        "Urbano Planejamento", 
        "Cais", 
        "Negras e negros afrodiaspóricos"
    ]
    for t in tests:
        res, logs = normalizer.normalize(t, return_info=True)
        print(f"'{t}' -> '{res}'")
        for l in logs:
            print(f"  [{l['cat']}] {l['original']} -> {l['mod']} ({l['just']})")
        print(f"  Chave: {normalizer.get_canonical_order(res)}")
