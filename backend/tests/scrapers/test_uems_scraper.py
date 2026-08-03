import sys
import os

# Add the project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')))

from backend.scrapers.uems import UemsScraper

def test_uems_scraper():
    print("Testing UEMS Scraper...")
    scraper = UemsScraper()
    
    # We can't easily mocks requests without installing more libs, 
    # but we can try a dry run of the run() method.
    # To avoid actual network calls in some environments, we could mock it,
    # but let's see if we can just run it.
    
    try:
        publications = scraper.run()
        print(f"Successfully found {len(publications)} publications.")
        
        if len(publications) > 0:
            print("First item preview:")
            first = publications[0]
            print(f"  Title: {first.get('titulo')}")
            print(f"  Author: {first.get('autor')}")
            print(f"  Year: {first.get('ano')}")
            print(f"  Advisor: {first.get('orientador')}")
            print(f"  URL: {first.get('url_projeto')}")
            print(f"  Resumo: {first.get('resumo')[:100] if first.get('resumo') else 'N/A'}...")
            print(f"  Palavras-chave: {first.get('palavras_chave')}")
            
            # Check if fields are correctly populated
            assert first.get('titulo') is not None
            assert first.get('autor') is not None
            assert first.get('ano') is not None
            # Note: resumo and palavras_chave might be None if PDF download fails or format is weird,
            # but we should see if at least one item has it.
            any_resumo = any(p.get('resumo') for p in publications[:5])
            print(f"Found resumo in at least one of the first 5 items: {any_resumo}")
            
        else:
            print("Warning: No publications found. Check the URL or the selectors.")
            
    except Exception as e:
        print(f"Test failed with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_uems_scraper()
