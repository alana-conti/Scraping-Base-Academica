import sys
import os

# Add backend to path so we can import scrapers
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from scrapers.pucgoias import PucGoiasScraper

def test():
    scraper = PucGoiasScraper()
    
    print("Testing _get_items_from_collection...")
    # Passing an empty set effectively forces it to fetch the first few items without skipping
    # To avoid fetching hundreds of items during test, let's just intercept the yield/return 
    # and maybe override the while True locally?
    # No, it's easier to just let it fetch one page by throwing an exception or limiting in the scraper if needed,
    # But since it's a test, let's just test `_extract_details` on the first link of the HTML in memory to be fast and safe.
    
    url = "https://tede2.pucgoias.edu.br/handle/tede/5328"
    print(f"Testing _extract_details for {url}...")
    
    dados = scraper._extract_details(url)
    
    import json
    # Print the resulting dict formatted carefully avoiding objects
    print(json.dumps(dados, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    test()
