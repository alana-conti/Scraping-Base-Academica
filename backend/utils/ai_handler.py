import os
import json
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

BATCH_TMP_DIR = Path(__file__).resolve().parents[2] / "tmp"

class AIHandler:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        # self.api_key = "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"
        # self.base_url = "https://api.openai.com/v1"
        self.model = os.getenv("OPENAI_MODEL", "text-embedding-3-large")
        
        if not self.api_key:
            self.client = None
            print("AVISO: OPENAI_API_KEY não encontrada no ambiente.")
        else:
            self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)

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

    def create_batch_file(self, data_list, filename="batch_input.jsonl"):
        """
        Cria um arquivo .jsonl temporário no formato exigido pela OpenAI Batch API.
        data_list: lista de dicionários com {"id": db_id, "text": "..."}
        """
        file_path = self.get_batch_temp_path(filename)
        with open(file_path, 'w', encoding='utf-8') as f:
            for item in data_list:
                # Esquema oficial: https://platform.openai.com/docs/guides/batch
                request = {
                    "custom_id": f"pub_{item['id']}",
                    "method": "POST",
                    "url": "/v1/embeddings",
                    "body": {
                        "model": self.model,
                        "input": item['text'].replace("\n", " ").strip()
                    }
                }
                f.write(json.dumps(request) + '\n')
        return str(file_path)

    @staticmethod
    def get_batch_temp_path(filename: str) -> Path:
        """Retorna um caminho seguro para arquivos JSONL temporários de batch."""
        BATCH_TMP_DIR.mkdir(parents=True, exist_ok=True)
        return BATCH_TMP_DIR / Path(filename).name

    @staticmethod
    def cleanup_batch_file(file_path: str) -> None:
        """Remove o arquivo local de batch depois de sua submissão bem-sucedida."""
        try:
            Path(file_path).unlink(missing_ok=True)
        except OSError as e:
            print(f"Aviso: não foi possível remover o arquivo temporário {file_path}: {e}")

    @staticmethod
    def get_submitted_batch_reference(file_path: str) -> str:
        """Gera uma referência de auditoria que não aponta para um arquivo local removido."""
        return f"submitted://{Path(file_path).name}"

    def start_batch_job(self, file_path):
        """
        Faz upload do arquivo e inicia o job de processamento em lote.
        """
        if not self.client:
            raise Exception("Cliente OpenAI não configurado.")
            
        # 1. Upload do arquivo
        with open(file_path, "rb") as f:
            openai_file = self.client.files.create(file=f, purpose="batch")
            
        # 2. Criação do Batch
        batch_job = self.client.batches.create(
            input_file_id=openai_file.id,
            endpoint="/v1/embeddings",
            completion_window="24h"
        )
        
        return batch_job

    def check_batch_status(self, batch_id):
        """
        Consulta o status de um job de lote.
        """
        if not self.client:
            raise Exception("Cliente OpenAI não configurado.")
        return self.client.batches.retrieve(batch_id)

    def get_batch_results(self, output_file_id):
        """
        Baixa e decodifica o conteúdo do arquivo de resultados.
        """
        if not self.client:
            raise Exception("Cliente OpenAI não configurado.")
        
        content = self.client.files.content(output_file_id)
        # O conteúdo é uma sequência de bytes representando várias linhas JSONL
        return content.text.strip().split('\n')
