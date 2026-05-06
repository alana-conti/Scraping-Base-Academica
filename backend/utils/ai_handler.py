import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class AIHandler:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.model = os.getenv("OPENAI_MODEL", "text-embedding-3-large")
        
        if not self.api_key:
            self.client = None
            print("AVISO: OPENAI_API_KEY não encontrada no ambiente.")
        else:
            self.client = OpenAI(api_key=self.api_key)

    def get_embedding(self, text):
        """
        Gera um embedding para o texto fornecido usando o modelo da OpenAI.
        """
        if not self.client:
            raise Exception("Cliente OpenAI não configurado. Verifique a chave de API no arquivo .env.")
            
        try:
            # Limpeza básica do texto
            text = text.replace("\n", " ").strip()
            
            response = self.client.embeddings.create(
                input=[text],
                model=self.model
            )
            
            # Retorna a lista de floats (o vetor)
            return response.data[0].embedding
        except Exception as e:
            print(f"Erro ao gerar embedding na OpenAI: {e}")
            raise e

    def get_embeddings_batch(self, texts):
        """
        Gera embeddings para uma lista de textos em uma única chamada.
        Útil para processamento em massa.
        """
        if not self.client:
            raise Exception("Cliente OpenAI não configurado.")
            
        try:
            # Limpeza básica de cada texto
            cleaned_texts = [t.replace("\n", " ").strip() for t in texts]
            
            response = self.client.embeddings.create(
                input=cleaned_texts,
                model=self.model
            )
            
            return [item.embedding for item in response.data]
        except Exception as e:
            print(f"Erro ao gerar batch de embeddings na OpenAI: {e}")
            raise e
