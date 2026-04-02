import sqlite3
import os

db_path = "c:\\Users\\vande\\Documents\\Mestrado Alana\\Maiko-dissertação\\Scraping Teses e Dissertações\\academic_data.db"
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get the internal ID of PUC Goiás PPGs/University.
# Based on previous mentions, it's University ID 14 or PPG ID 14.
# Let's just query by University name or PPG name just to be safe.
query = """
SELECT p.id, p.palavras_chave 
FROM publications p
JOIN ppgs on p.ppg_id = ppgs.id
JOIN universities u on ppgs.university_id = u.id
WHERE u.name LIKE '%PUC%GOIÁS%' OR u.name LIKE '%PUC%GOIAS%'
"""
cursor.execute(query)
rows = cursor.fetchall()

if not rows:
    # Try finding the exact id=14
    print("Not found by name, trying PPG ID 14")
    cursor.execute("SELECT id, palavras_chave FROM publications WHERE ppg_id = 14")
    rows = cursor.fetchall()

lines = []
for r in rows:
    pub_id = r[0]
    kw = r[1] if r[1] else ""
    lines.append(f"{pub_id}: {{{kw}}},")

# Write to a file to be safe if it's too long, print the first few
out_file = "puc_goias_keywords.txt"
with open(out_file, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print(f"Found {len(rows)} publications. Sample:")
for line in lines[:10]:
    print(line)

conn.close()
