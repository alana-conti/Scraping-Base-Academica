import requests
from bs4 import BeautifulSoup

def inspect_page():
    # URL from the screenshot (ID 370289 is in the screenshot)
    # The screenshot shows: bu.furb.br/consulta/portalConsulta/recuperaMfnCompleto.php?menu=avancada&CdMFN=370289
    url = "https://bu.furb.br/consulta/portalConsulta/recuperaMfnCompleto.php?menu=avancada&CdMFN=370289"
    
    print(f"Fetching {url}...")
    try:
        response = requests.get(url, verify=False)
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Look for "Referência" text or tabs
        tabs = soup.find_all('a', string=lambda t: t and 'Referência' in t)
        print("\n--- Found 'Referência' links/tabs ---")
        for t in tabs:
            print(t)
            print(t.parent)
            
        # Check if the reference text is hidden in the page
        # The screenshot shows specific text: "POULSON, Leoneid..."
        # Let's see if we can find that text in the HTML (maybe it's already there but hidden)
        print("\n--- Searching for Author Name (POULSON) to see context ---")
        author_text = soup.find_all(string=lambda t: t and 'POULSON' in t)
        for t in author_text:
            print(f"Found match in <{t.parent.name}>: {t.strip()[:100]}...")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    inspect_page()
