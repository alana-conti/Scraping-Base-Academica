import spacy
from spacy.matcher import PhraseMatcher
from spacy.tokens import Doc
import re
import string

class NLPProcessor:
    def __init__(self, model_name="pt_core_news_lg"):
        print(f"Carregando modelo spaCy: {model_name}...")
        self.nlp = spacy.load(model_name)
        
        # Expressões compostas para preservar (n-gramas)
        self.compound_expressions = [
            "desenvolvimento regional",
            "políticas públicas",
            "planejamento urbano",
            "dinâmicas regionais"
        ]
        
        # Termos importantes que não devem ser removidos (mesmo que pareçam comuns)
        self.important_terms = [
            "território",
            "sustentabilidade",
            "desenvolvimento",
            "regional",
            "públicas",
            "políticas",
            "planejamento",
            "urbano",
            "dinâmicas"
        ]
        
        # Configurar o matcher para unir as expressões compostas
        self.matcher = PhraseMatcher(self.nlp.vocab, attr="LOWER")
        patterns = [self.nlp.make_doc(text) for text in self.compound_expressions]
        self.matcher.add("COMPOUND_UNITS", patterns)

    def preprocess(self, text):
        if not text:
            return {
                "tokenizacao": "",
                "stopwords_simbolos": "",
                "lematizacao": ""
            }

        # 1. Limpeza básica (preservando acentos e cedilha)
        text = text.lower()
        # Remove pontuação, mas mantém espaços
        text = re.sub(f"[{re.escape(string.punctuation)}]", " ", text)
        # Remove múltiplos espaços
        text = re.sub(r"\s+", " ", text).strip()

        # 2. Processamento spaCy
        doc = self.nlp(text)
        
        # 3. Unir n-gramas detectados
        with doc.retokenize() as retokenizer:
            matches = self.matcher(doc)
            for match_id, start, end in matches:
                span = doc[start:end]
                # Une com underscore para manter como uma unidade (ex: desenvolvimento_regional)
                retokenizer.merge(span, attrs={"LEMMA": span.text.replace(" ", "_"), "POS": "NOUN"})

        # 4. Tokenização (todos os tokens válidos)
        tokens = [t.text for t in doc if not t.is_space]
        tokenizacao_str = " ".join(tokens)

        # 5. Remoção de Stopwords e Símbolos
        # Preserva os termos importantes e n-gramas (que agora têm underscore)
        clean_tokens = []
        for t in doc:
            # Condições para manter o token:
            # - Não é stopword OU está na lista de termos importantes
            # - Não é pontuação/símbolo
            # - Não é número (opcional, geralmente removido em NLP acadêmico)
            is_important = (t.text in self.important_terms) or ("_" in t.text)
            if (not t.is_stop or is_important) and not t.is_punct and not t.is_digit:
                clean_tokens.append(t.text)
        
        stopwords_simbolos_str = " ".join(clean_tokens)

        # 6. Lematização
        # Usamos o lemma do spaCy, mas garantimos que n-gramas preservam sua forma unida
        lemmas = []
        for t in doc:
            is_important = (t.text in self.important_terms) or ("_" in t.text)
            if (not t.is_stop or is_important) and not t.is_punct and not t.is_digit:
                # Se for n-grama, o lemma já foi definido no retokenize.merge
                lemmas.append(t.lemma_)
        
        lematizacao_str = " ".join(lemmas)

        return {
            "tokenizacao": tokenizacao_str,
            "stopwords_simbolos": stopwords_simbolos_str,
            "lematizacao": lematizacao_str
        }

if __name__ == "__main__":
    # Teste rápido
    processor = NLPProcessor()
    sample = "O desenvolvimento regional e as políticas públicas são fundamentais para o território e a sustentabilidade."
    res = processor.preprocess(sample)
    print(f"Original: {sample}")
    print(f"Tokenização: {res['tokenizacao']}")
    print(f"Limpo: {res['stopwords_simbolos']}")
    print(f"Lematização: {res['lematizacao']}")
