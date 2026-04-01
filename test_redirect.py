import requests

url = "https://bibliodigital.unijui.edu.br:4000/bitstreams/a7cc2876-cd2f-43b2-bb4d-156d102b06fc/download"
try:
    resp = requests.head(url, timeout=30, verify=False, allow_redirects=True)
    with open("redirect_test.log", "w", encoding="utf-8") as f:
        f.write(f"Url final: {resp.url}\n")
        f.write(f"Status: {resp.status_code}\n")
        
    resp2 = requests.head(url, timeout=30, verify=False, allow_redirects=False)
    with open("redirect_test.log", "a", encoding="utf-8") as f:
        f.write(f"Redirect (no allow): {resp2.headers.get('Location')}\n")

except Exception as e:
    with open("redirect_test.log", "w", encoding="utf-8") as f:
        f.write(f"Error: {e}\n")
