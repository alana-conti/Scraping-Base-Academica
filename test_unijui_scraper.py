import sys
import pprint

sys.path.append(r'c:\Users\vande\Documents\Mestrado Alana\Maiko-dissertação\Scraping Teses e Dissertações')
from backend.scrapers.unijui import UnijuiScraper

try:
    with open("test_unijui.log", "w", encoding="utf-8") as f:
        scraper = UnijuiScraper()
        f.write("Testing extraction...\n")
        dados = scraper._extract_details("https://bibliodigital.unijui.edu.br/items/cd6aba07-b744-436e-9ab9-3bd40938479f")
        f.write(pprint.pformat(dados) + "\n")
except Exception as e:
    with open("test_unijui.log", "a", encoding="utf-8") as f:
        f.write(f"Exception: {e}\n")
