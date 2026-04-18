import sqlite3

def inspect_keywords():
    try:
        conn = sqlite3.connect('academic_data.db')
        cursor = conn.cursor()
        
        # Get total publications
        cursor.execute("SELECT COUNT(*) FROM publications")
        total = cursor.fetchone()[0]
        print(f"Total publications: {total}")
        
        # Get keywords
        cursor.execute("SELECT id, palavras_chave FROM publications WHERE palavras_chave IS NOT NULL AND palavras_chave != '' LIMIT 100")
        rows = cursor.fetchall()
        
        print("\nSample Keywords (Top 100 populated):")
        for row in rows:
            print(f"ID {row[0]}: {row[1]}")
            
        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == '__main__':
    inspect_keywords()
