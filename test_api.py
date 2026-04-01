import requests

try:
    response = requests.post("http://127.0.0.1:8000/scrape/unijui")
    print(response.json())
except Exception as e:
    print(f"Error calling API: {e}")
