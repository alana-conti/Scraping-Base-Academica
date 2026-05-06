from backend.database import connection, models
from backend.utils.ai_handler import AIHandler
from sqlalchemy.orm import Session
import sys
import os
import json
import time

# Add root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

def generate_ai_embeddings():
    print("Iniciando o processo de geração de Embeddings via IA (OpenAI)...")
    
    db = connection.SessionLocal()
    ai = AIHandler()
    
    try:
        # 1. Buscar todas as universidades que possuem publicações pendentes
        universities = db.query(models.Publication.universidade).join(
            models.PublicationEmbedding, models.Publication.id == models.PublicationEmbedding.publication_id
        ).filter(
            (models.PublicationEmbedding.embeddings_ia == None) | 
            (models.PublicationEmbedding.embeddings_ia == '')
        ).distinct().all()
        
        universities = [u[0] for u in universities]
        
        if not universities:
            print("Nenhum registro pendente de embeddings de IA.")
            return

        print(f"Encontradas {len(universities)} universidades com registros pendentes.")
        print("IMPORTANTE: Este processo consome créditos da API OpenAI.")
        
        # 2. Processar Universidade por Universidade
        for univ in universities:
            print(f"\n--- Processando Universidade: {univ} ---")
            
            pending = db.query(models.PublicationEmbedding).join(
                models.Publication, models.Publication.id == models.PublicationEmbedding.publication_id
            ).filter(
                models.Publication.universidade == univ,
                (models.PublicationEmbedding.embeddings_ia == None) | 
                (models.PublicationEmbedding.embeddings_ia == '')
            ).all()
            
            total_univ = len(pending)
            print(f"Registros pendentes para {univ}: {total_univ}")
            
            # Processamento em Lotes dentro da universidade
            batch_size = 20
            for i in range(0, total_univ, batch_size):
                batch = pending[i : i + batch_size]
                texts = [r.texto_concatenado for r in batch]
                
                try:
                    print(f"  > Lote {i // batch_size + 1} ({len(texts)} registros)...")
                    vectors = ai.get_embeddings_batch(texts)
                    
                    for idx, r in enumerate(batch):
                        r.embeddings_ia = json.dumps(vectors[idx])
                    
                    db.commit()
                    
                except Exception as e:
                    db.rollback()
                    print(f"Erro ao processar lote da universidade {univ}: {e}")
                    print("Pulando para a próxima universidade ou interrompendo se for erro de API...")
                    if "api_key" in str(e).lower() or "quota" in str(e).lower():
                        return # Interrompe tudo se for erro crítico de conta
                    break # Tenta a próxima universidade se for erro de registro específico
            
            print(f"Concluído processamento de {univ}.")
        
        print("\nProcesso de Embeddings de IA finalizado.")

    except Exception as e:
        print(f"Erro geral: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    # Verificação de segurança: Não executa automaticamente sem a chave
    if not os.getenv("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY") == "seu_token_aqui":
        print("ERRO: Configure a sua OPENAI_API_KEY no arquivo .env antes de executar este script.")
        sys.exit(1)
        
    # Solicitação de confirmação manual (safety first)
    confirm = input("Este script enviará dados para a OpenAI e consumirá créditos. Deseja continuar? (S/N): ")
    if confirm.upper() == 'S':
        generate_ai_embeddings()
    else:
        print("Operação cancelada pelo usuário.")
