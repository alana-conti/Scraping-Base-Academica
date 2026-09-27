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
        # 1. Publicações pendentes = com linha de embedding mas sem vetor no Chroma
        # (fallback p/ coluna legada quando o Chroma ainda está vazio).
        from backend.vectorstore import store as _vs

        try:
            have = _vs.existing_ids("ai", "completo")
        except Exception:
            have = set()
        legacy_col = hasattr(models.PublicationEmbedding, "embeddings_ia")

        uni_rows = (
            db.query(models.University.name, models.Publication.id)
            .join(models.PPG, models.PPG.university_id == models.University.id)
            .join(models.Publication, models.Publication.ppg_id == models.PPG.id)
            .join(
                models.PublicationEmbedding,
                models.PublicationEmbedding.publication_id == models.Publication.id,
            )
            .all()
        )
        if have or not legacy_col:
            pending_pairs = [(u, p) for u, p in uni_rows if int(p) not in have]
        else:
            emb_ids = {
                r.publication_id
                for r in db.query(models.PublicationEmbedding)
                .filter(
                    (models.PublicationEmbedding.embeddings_ia == None)
                    | (models.PublicationEmbedding.embeddings_ia == "")
                )
                .all()
            }
            pending_pairs = [(u, p) for u, p in uni_rows if p in emb_ids]
        universities = sorted({u for u, _ in pending_pairs})
        
        if not universities:
            print("Nenhum registro pendente de embeddings de IA.")
            return

        print(f"Encontradas {len(universities)} universidades com registros pendentes.")
        print("IMPORTANTE: Este processo consome créditos da API OpenAI.")
        
        # 2. Processar Universidade por Universidade
        for univ in universities:
            print(f"\n--- Processando Universidade: {univ} ---")
            
            pending_ids = {p for u, p in pending_pairs if u == univ}
            pending = (
                db.query(models.PublicationEmbedding)
                .filter(models.PublicationEmbedding.publication_id.in_(pending_ids))
                .all()
                if pending_ids
                else []
            )
            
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
                        from backend.vectorstore import store as _vs

                        pub = r.publication if hasattr(r, "publication") else None
                        _vs.save_embedding(
                            "ai", "completo", int(r.publication_id), vectors[idx],
                            document=getattr(r, "texto_concatenado", None),
                            metadata=_vs.build_metadata(pub) if pub is not None else None,
                            db_record=r,
                        )
                    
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
