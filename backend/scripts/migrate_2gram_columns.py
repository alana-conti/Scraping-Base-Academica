import sys
import os
from sqlalchemy import text

# Add the project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.database import connection

def run_migration():
    print("Iniciando migração para colunas de 2-gram...")
    engine = connection.engine
    columns_to_add = [
        ("vetorizacao_tf_idf_2gram", "TEXT"),
        ("similaridade_cos_tf_idf_2gram", "TEXT"),
        ("coordenadas_tf_idf_2gram", "TEXT")
    ]
    with engine.connect() as conn:
        for col_name, col_type in columns_to_add:
            try:
                # SQLAlchemy 2.0+ require commit or execution inside a transaction
                conn.execute(text(f"ALTER TABLE publication_embeddings_reduzido ADD COLUMN {col_name} {col_type}"))
                # Commit manually if not in transaction autocommit
                conn.commit()
                print(f"Coluna '{col_name}' adicionada com sucesso.")
            except Exception as e:
                # Se a coluna já existir, o SQLite lançará um erro
                print(f"Aviso: Não foi possível adicionar '{col_name}' (provavelmente já existe): {e}")

if __name__ == "__main__":
    run_migration()
