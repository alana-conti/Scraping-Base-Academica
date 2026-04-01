import requests
from bs4 import BeautifulSoup
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://bibliodigital.unijui.edu.br/collections/5594e6f7-e8c2-4406-88f2-1e5c734b0298/search?spc.page=1"
try:
    resp = requests.get(url, timeout=30, verify=False)
    with open("search_test.log", "w", encoding="utf-8") as f:
        soup = BeautifulSoup(resp.text, "html.parser")
        anchors = soup.find_all('a', href=lambda h: h and '/items/' in h)
        f.write(f"Status: {resp.status_code}\n")
        f.write(f"Total links found: {len(anchors)}\n")
        if len(anchors) == 0:
            f.write("Printing some text of the body to see what we got:\n")
            f.write(resp.text[:2000])
except Exception as e:
    with open("search_test.log", "w", encoding="utf-8") as f:
        f.write(f"Error: {e}\n")
