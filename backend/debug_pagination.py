import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

url = "https://research.ebsco.com/c/5ovcoe/search/results?q=Planejamento+Urbano+e+Regional&autocorrect=n&expanders=fullText&expanders=concept&facetFilter=sourceTypes%3ANTUwRFM%3D&limiters=FT1%3AY&searchMode=all&searchSegment=all-results&sqId=sq%3Aa84ecad4-9d69-4bf0-be1b-6bf7765f5b01&skipResultsFetch=true"

options = Options()
options.add_argument("--headless")
options.add_argument("--lang=pt-BR")
options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36")
options.add_argument("--disable-gpu")
options.add_argument("--no-sandbox")

print("Iniciando Selenium...")
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

try:
    print(f"Acessando {url}")
    driver.get(url)
    time.sleep(15)  # give it plenty of time to hydrate the spa
    
    html = driver.page_source
    soup = BeautifulSoup(html, "html.parser")
    
    # procure the pagination container block
    page_buttons = soup.find_all("button")
    links = soup.find_all("a")
    print("\n--- BOTOES ENCONTRADOS ---")
    for b in page_buttons:
        text = b.get_text(strip=True).lower()
        aria = b.get("aria-label", "").lower()
        if "próxim" in text or "próxim" in aria or "next" in text or "next" in aria or "mais" in text or "mais" in aria or "carregar" in text or "load" in text:
            print(f"BOTAO CANDIDATO: text='{text}', aria='{aria}', class='{b.get('class')}'")

    print("\n--- LINKS ENCONTRADOS ---")
    for a in links:
        text = a.get_text(strip=True).lower()
        aria = a.get("aria-label", "").lower()
        if "próxim" in text or "próxim" in aria or "next" in text or "next" in aria or "mais" in text or "mais" in aria or "carregar" in text or "load" in text:
            print(f"LINK CANDIDATO: text='{text}', aria='{aria}', class='{a.get('class')}'")
            
    # Also find span or anything with Next
    print("\n--- QUALQUER TAG COM 'Next' ou 'Próxim' ---")
    for el in soup.find_all(lambda tag: tag.name not in ['script', 'style', 'path', 'svg'] and ("próxim" in tag.get_text(strip=True).lower() or "next" in tag.get_text(strip=True).lower())):
        print(f"TAG: {el.name}, text='{el.get_text(strip=True)}', aria='{el.get('aria-label')}'")

except Exception as e:
    print("ERRO:", e)
finally:
    driver.quit()
