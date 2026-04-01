import requests

url = "https://bibliodigital.unijui.edu.br:8443/server/api/discover/search/objects?scope=5594e6f7-e8c2-4406-88f2-1e5c734b0298&page=0&size=20"
try:
    resp = requests.get(url, timeout=30, verify=False)
    with open("search_api_test2.log", "w", encoding="utf-8") as f:
        f.write(f"Status: {resp.status_code}\n")
        f.write("Response:\n")
        f.write(resp.text[:2000])
except Exception as e:
    with open("search_api_test2.log", "w", encoding="utf-8") as f:
        f.write(f"Error: {e}\n")
