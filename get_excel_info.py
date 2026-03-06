import pandas as pd
import json

try:
    df = pd.read_excel(r'c:\Users\vande\Documents\Mestrado Alana\Maiko-dissertação\Scraping Teses e Dissertações\Informações PPGs.xlsx')
    info = {
        "columns": df.columns.tolist(),
        "head": df.head(5).to_dict(orient='records')
    }
    with open('excel_info.json', 'w', encoding='utf-8') as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    print("Success")
except Exception as e:
    with open('excel_error.txt', 'w', encoding='utf-8') as f:
        f.write(str(e))
    print("Error")
