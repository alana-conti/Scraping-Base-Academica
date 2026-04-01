import requests
import urllib3
urllib3.disable_warnings()

url = "https://bibliodigital.unijui.edu.br:8443/server/api/core/bitstreams/a7cc2876-cd2f-43b2-bb4d-156d102b06fc/content"
try:
    resp = requests.head(url, timeout=30, verify=False, allow_redirects=True)
    with open("redirect_test.log", "w", encoding="utf-8") as f:
        f.write(f"Url final: {resp.url}\n")
        f.write(f"Status: {resp.status_code}\n")
        f.write(f"Content-Type: {resp.headers.get('Content-Type')}\n")
        f.write(f"Content-Disposition: {resp.headers.get('Content-Disposition')}\n")

except Exception as e:
    with open("redirect_test.log", "w", encoding="utf-8") as f:
        f.write(f"Error: {e}\n")
