"""
Manual test script for the UNISC scraper.
Tests extraction of a single known publication page.
"""
import sys
import os

# Ensure project root is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.scrapers.unisc import UniscScraper


def test_single_extraction():
    print("--- Manual UNISC Scraper Test ---\n")
    scraper = UniscScraper()

    test_url = "https://repositorio.unisc.br/jspui/handle/11624/3903"
    print(f"URL de teste: {test_url}\n")

    details = scraper._extract_details(test_url)

    if not details:
        print("FALHA: Nenhum dado extraído.")
        return

    print("--- Resultado da Extração ---")
    for key, value in details.items():
        display = value
        if isinstance(value, str) and len(value) > 120:
            display = value[:120] + "..."
        print(f"  {key:25s}: {display}")

    # Validations
    print("\n--- Validações ---")
    checks = {
        "titulo": details.get("titulo"),
        "autor": details.get("autor"),
        "ano": details.get("ano"),
        "orientador": details.get("orientador"),
        "coorientador": details.get("coorientador"),
        "tipo_documento": details.get("tipo_documento"),
        "assuntos": details.get("assuntos"),
        "resumo_llm": details.get("resumo_llm"),
        "link_pdf": details.get("link_pdf"),
        "referencia": details.get("referencia"),
    }

    all_ok = True
    for field, value in checks.items():
        status = "OK" if value else "VAZIO"
        if not value:
            all_ok = False
        print(f"  {field:25s}: {status}")

    print(f"\n{'SUCCESS' if all_ok else 'WARNING: Alguns campos estão vazios'}")


if __name__ == "__main__":
    test_single_extraction()
