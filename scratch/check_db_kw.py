import sqlite3
conn = sqlite3.connect('academic_data.db')
c = conn.cursor()
c.execute("SELECT DISTINCT palavras_chave FROM publications")
rows = c.fetchall()
found = False
for (row,) in rows:
    if not row: continue
    if "Negra" in row or "negra" in row or "Negro" in row or "negro" in row:
        print(f"FOUND: {row}")
        found = True
if not found:
    print("Nenhuma ocorrência de 'Negra/o' encontrada na coluna palavras_chave.")
conn.close()
