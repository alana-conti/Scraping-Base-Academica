import requests
from bs4 import BeautifulSoup
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://bibliodigital.unijui.edu.br/items/cd6aba07-b744-436e-9ab9-3bd40938479f"
res = requests.get(url, verify=False)
soup = BeautifulSoup(res.text, "html.parser")

print("--- Meta tags ---")
for meta in soup.find_all("meta"):
    if "name" in meta.attrs and any(k in meta["name"] for k in ["citation", "DC"]):
        print(meta["name"], "=", meta.get("content"))
