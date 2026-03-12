import requests
import sys
import os
import time

# Adicionar o backend ao path para importar modelos e db
sys.path.append(os.path.abspath("backend"))
from database import connection, models

def check_pdf_link(url):
    try:
        # Tentar HEAD primeiro para economizar banda
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.head(url, allow_redirects=True, timeout=10, headers=headers)
        
        # Se HEAD falhar (alguns servidores não suportam), tentar GET parcial
        if response.status_code != 200:
            response = requests.get(url, allow_redirects=True, timeout=10, headers=headers, stream=True)
            
        content_type = response.headers.get('Content-Type', '').lower()
        
        if response.status_code == 200:
            if 'application/pdf' in content_type:
                return True, "OK (application/pdf)"
            elif url.lower().endswith('.pdf'):
                return True, f"OK (Ends with .pdf, but Content-Type: {content_type})"
            else:
                return False, f"Not a PDF (Content-Type: {content_type})"
        else:
            return False, f"HTTP Error {response.status_code}"
            
    except requests.exceptions.Timeout:
        return False, "Timeout"
    except requests.exceptions.ConnectionError:
        return False, "Connection Error"
    except Exception as e:
        return False, f"Error: {str(e)}"

def main():
    db = connection.SessionLocal()
    try:
        publications = db.query(models.Publication).filter(models.Publication.link_pdf.isnot(None)).all()
        total = len(publications)
        print(f"Total de publicações para testar: {total}")
        
        # Para teste inicial, vamos limitar a 10
        publications = publications[:10]
        total = len(publications)
        print("Testando apenas os primeiros 10 para verificação...")
        
        broken_links = []
        
        for i, pub in enumerate(publications):
            url = pub.link_pdf
            if not url or url == 'N/A':
                continue
                
            print(f"[{i+1}/{total}] Verificando ID {pub.id}...", end='\r')
            is_valid, message = check_pdf_link(url)
            
            if not is_valid:
                broken_links.append({
                    "id": pub.id,
                    "titulo": pub.titulo,
                    "url": url,
                    "erro": message
                })
                print(f"\n[{i+1}/{total}] ID {pub.id}: FALHA - {message}")
            else:
                if (i + 1) % 10 == 0:
                    print(f"\n[{i+1}/{total}] Verificados {i+1} links...")
            
            # Pequeno delay para não sobrecarregar servidores
            time.sleep(0.1)

        print("\n--- RESULTADO FINAL ---")
        if not broken_links:
            print("Todos os links de PDF estão funcionando corretamente!")
        else:
            print(f"Total de links problemáticos encontrados: {len(broken_links)}")
            for item in broken_links:
                print(f"ID: {item['id']} | Título: {item['titulo'][:50]}... | Erro: {item['erro']} | URL: {item['url']}")
                
    finally:
        db.close()

if __name__ == "__main__":
    main()
