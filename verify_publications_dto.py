import requests
import json

def verify():
    url = "http://127.0.0.1:8000/publications/"
    try:
        response = requests.get(url, params={"limit": 1})
        if response.status_code == 200:
            data = response.json()
            if "data" in data and len(data["data"]) > 0:
                pub = data["data"][0]
                print("Verification successful!")
                print(f"Publication Title: {pub.get('titulo')}")
                print(f"University: {pub.get('universidade')}")
                print(f"PPG: {pub.get('ppg')}")
                
                if "universidade" in pub and "ppg" in pub:
                    return True
                else:
                    print("Missing fields in response.")
                    return False
            else:
                print("No data returned from API. Make sure the database has publications.")
                return False
        else:
            print(f"API returned status code {response.status_code}")
            return False
    except Exception as e:
        print(f"Error connecting to API: {e}")
        return False

if __name__ == "__main__":
    verify()
