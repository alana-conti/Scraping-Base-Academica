from backend.scrapers.furb import FurbScraper
import time

def test_single_furb_scraping():
    print("--- Starting Manual FURB Scraper Test ---")
    scraper = FurbScraper()
    
    # We will try to scrape just one specific URL if possible, or start the run and break early
    # But FurbScraper.run() does a search first.
    # Let's try to simulate the process by calling internal methods if we can,
    # or just run it and stop after 1 item.
    
    print("Initializing driver...")
    driver = scraper._setup_driver()
    
    # URL of a specific thesis/dissertation that is likely to have a reference
    # This is a known URL from previous context or a search result
    # If we don't have one, we have to search.
    # Let's do a quick search and pick the first one.
    
    try:
        print("Navigating to search page...")
        base_url = "https://bu.furb.br/consulta/portalConsulta/pesqAvancada2.php?menu=avancada&pesqNova=S&tpConsulta1=2&expBusca1=desenvolvimento+regional&tpOperador1=E&tpConsulta2=0&expBusca2=&tpOperador2=E&tpConsulta3=0&expBusca3=&cdBibDep=ALL&tpMaterial=DS&pesqAcervo=T"
        driver.get(base_url)
        
        from selenium.webdriver.common.by import By
        from bs4 import BeautifulSoup
        
        print("Getting first result link...")
        links = driver.find_elements(By.CSS_SELECTOR, "div.result_search a[href*='recuperaMfnCompleto.php']")
        
        if not links:
            print("No results found to test.")
            return
            
        first_link = links[0].get_attribute('href')
        print(f"Testing URL: {first_link}")
        
        # Now use the extractor method
        print("Extracting details...")
        details = scraper.extrair_detalhes_da_pagina(driver, first_link, "Dissertação")
        
        print("\n--- Extraction Result ---")
        if details:
            print(f"Título: {details.get('titulo')}")
            print(f"Autor: {details.get('autor')}")
            print(f"Referência: {details.get('referencia')}")
            
            if details.get('referencia'):
                print("\nSUCCESS: Reference extracted!")
            else:
                print("\nWARNING: Reference is empty.")
        else:
            print("Failed to extract details.")
            
    except Exception as e:
        print(f"Test failed with error: {e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    test_single_furb_scraping()
