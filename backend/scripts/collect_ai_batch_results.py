import os
import sys
import json

# Adiciona o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.database import connection, models
from backend.utils.ai_handler import AIHandler

def collect_results(batch_id=None, rebuild_topology=True):
    if not batch_id:
        if os.path.exists("last_batch_id.txt"):
            with open("last_batch_id.txt", "r") as f:
                batch_id = f.read().strip()
        else:
            print("Nenhum ID de lote fornecido e 'last_batch_id.txt' não encontrado.")
            return

    print(f"=== Consultando Status do Lote: {batch_id} ===")
    
    ai = AIHandler()
    db = connection.SessionLocal()
    
    try:
        job = ai.check_batch_status(batch_id)
        print(f"Status Atual: {job.status}")
        
        if job.status == "completed":
            print("O lote foi concluído! Baixando resultados...")
            output_file_id = job.output_file_id
            results_jsonl = ai.get_batch_results(output_file_id)
            
            print(f"Processando {len(results_jsonl)} resultados...")
            
            success_count = 0
            for line in results_jsonl:
                if not line.strip():
                    continue
                    
                res = json.loads(line)
                custom_id = res.get("custom_id") # Ex: "pub_123"
                
                if not custom_id or "response" not in res:
                    continue
                
                db_id = int(custom_id.replace("pub_", ""))
                
                # Extrair embedding
                response_body = res["response"].get("body", {})
                if "data" in response_body and len(response_body["data"]) > 0:
                    embedding = response_body["data"][0]["embedding"]
                    
                    # Atualizar banco de dados (legado, se a coluna existir) + ChromaDB
                    record = db.query(models.PublicationEmbedding).filter(models.PublicationEmbedding.id == db_id).first()
                    if record:
                        from backend.vectorstore import store as _vs

                        pub = record.publication
                        _vs.save_embedding(
                            "ai", "completo", int(record.publication_id), embedding,
                            document=getattr(record, "texto_concatenado", None),
                            metadata=_vs.build_metadata(pub) if pub is not None else None,
                            db_record=record,
                        )
                        success_count += 1
            
            db.commit()
            print(f"\n✅ Sucesso! {success_count} registros atualizados no banco de dados.")

            # Rebuild automático do cache topológico persistido — embeddings mudaram,
            # então os runs/IPG precisam refletir o novo estado. Nunca quebra a coleta.
            if success_count and rebuild_topology:
                try:
                    from backend.topology.cache_builder import build_runs
                    print("=== Rebuild do cache topológico (ai/completo + tfidf/completo) ===")
                    for result in build_runs(db, force=True):
                        print(result)
                except Exception as e:
                    print(f"[topology] rebuild skip (coleta preservada): {e}")
            
            # Limpar arquivo de ID se desejar
            # os.remove("last_batch_id.txt")
            
        elif job.status == "failed":
            print(f"O lote falhou. Erro: {job.errors}")
        else:
            print(f"O lote ainda está em processamento ({job.status}).")
            if job.metadata:
                completed = job.request_counts.completed
                total = job.request_counts.total
                print(f"Progresso: {completed}/{total} requisições concluídas.")
            print("Tente novamente mais tarde.")

    except Exception as e:
        print(f"Erro ao coletar resultados: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    if not os.getenv("OPENAI_API_KEY"):
        print("ERRO: OPENAI_API_KEY não configurada no .env")
        sys.exit(1)

    positional = [a for a in sys.argv[1:] if not a.startswith("--")]
    target_id = positional[0] if positional else None
    rebuild = "--no-topology-rebuild" not in sys.argv
    collect_results(target_id, rebuild_topology=rebuild)
