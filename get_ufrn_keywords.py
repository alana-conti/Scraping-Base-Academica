import sqlite3
import os

# Caminho para o banco de dados
db_path = 'academic_data.db'

if not os.path.exists(db_path):
    print("Banco de dados não encontrado.")
    exit()

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 1. Buscar o ID da UFRN (Deve ser 10, mas vamos conferir)
cursor.execute("SELECT id FROM universities WHERE name LIKE '%UFRN%'")
uni_row = cursor.fetchone()
if not uni_row:
    print("Universidade UFRN não encontrada no banco.")
    conn.close()
    exit()

uni_id = uni_row[0]

# 2. Buscar as publicações da UFRN através dos PPGs
query = """
SELECT p.id, p.palavras_chave 
FROM publications p
JOIN ppgs on p.ppg_id = ppgs.id
WHERE ppgs.university_id = ?
"""

cursor.execute(query, (uni_id,))
rows = cursor.fetchall()

if not rows:
    print(f"Nenhuma publicação encontrada para a UFRN (ID {uni_id}).")
else:
    for row in rows:
        pub_id = row[0]
        keywords = row[1] if row[1] else ""
        # Formato solicitado: ID: {"PALAVRAS-CHAVE"},
        print(f'{pub_id}: {{"{keywords}"}},')

conn.close()
