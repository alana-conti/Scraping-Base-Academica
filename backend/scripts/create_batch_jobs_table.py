"""
Cria a tabela 'batch_jobs' no banco de dados.
Execute: python backend/scripts/create_batch_jobs_table.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.database.connection import engine
from backend.database.models import Base, BatchJob

if __name__ == "__main__":
    print("Criando tabela 'batch_jobs'...")
    BatchJob.__table__.create(engine, checkfirst=True)
    print("Tabela 'batch_jobs' criada com sucesso (ou ja existia).")
