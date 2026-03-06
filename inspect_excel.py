import pandas as pd
import json
import sys

try:
    df = pd.read_excel(r'c:\Users\vande\Documents\Mestrado Alana\Maiko-dissertação\Scraping Teses e Dissertações\Informações PPGs.xlsx')
    print("Columns:", df.columns.tolist())
    print("Head:\n", df.head().to_json(orient='records'))
except Exception as e:
    print(f"Error: {e}")
