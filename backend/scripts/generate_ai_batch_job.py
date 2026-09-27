import os
import sys
import json
from datetime import datetime

# Adiciona o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.database import connection, models
from backend.utils.ai_handler import AIHandler

def start_batch_processing():
    print("=== Iniciando Preparação de Batch OpenAI ===")
    
    db = connection.SessionLocal()
    ai = AIHandler()
    
    try:
        if not ai.client:
            print("Cliente OpenAI não configurado. Verifique o .env.")
            return

        # 1. Buscar registros pendentes (Chroma como fonte; coluna legada como fallback)
        from backend.vectorstore import store as _vs

        rows = db.query(models.PublicationEmbedding).all()
        try:
            have = _vs.existing_ids("ai", "completo")
        except Exception:
            have = set()
        if have or not hasattr(models.PublicationEmbedding, "embeddings_ia"):
            pending = [r for r in rows if int(r.publication_id) not in have]
        else:
            pending = db.query(models.PublicationEmbedding).filter(
                (models.PublicationEmbedding.embeddings_ia == None) |
                (models.PublicationEmbedding.embeddings_ia == '')
            ).all()
        
        if not pending:
            print("Nenhum registro pendente de embeddings de IA.")
            return

        print(f"Total de registros pendentes encontrados: {len(pending)}")
        
        # 2. Preparar lista de dados
        data_list = []
        for r in pending:
            data_list.append({
                "id": r.id,
                "text": r.texto_concatenado
            })
            
        # 3. Criar arquivo JSONL
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"batch_input_{timestamp}.jsonl"
        file_path = ai.create_batch_file(data_list, filename=filename)
        print(f"Arquivo de lote criado: {file_path}")
        
        # 4. Iniciar Job
        confirm = input(f"Deseja enviar {len(data_list)} registros para a OpenAI via Batch API? (Custo aproximado: 50% de desconto) (S/N): ")
        if confirm.upper() != 'S':
            print("Operação cancelada.")
            AIHandler.cleanup_batch_file(file_path)
            return
            
        print("Enviando arquivo e iniciando job...")
        batch_job = ai.start_batch_job(file_path)
        AIHandler.cleanup_batch_file(file_path)
        
        batch_id = batch_job.id
        print(f"\n✅ Job de Lote iniciado com sucesso!")
        print(f"ID do Lote: {batch_id}")
        print(f"Status Inicial: {batch_job.status}")
        print(f"Janela de Conclusão: 24h")
        
        # Salva o ID para o próximo script
        with open("last_batch_id.txt", "w") as f:
            f.write(batch_id)
            
        print("\nGuarde este ID ou use o script 'collect_ai_batch_results.py' mais tarde.")

    except Exception as e:
        print(f"Erro no processo de batch: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    if not os.getenv("OPENAI_API_KEY"):
        print("ERRO: OPENAI_API_KEY não configurada no .env")
        sys.exit(1)
    start_batch_processing()
