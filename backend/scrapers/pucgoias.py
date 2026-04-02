import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

# Suppress SSL warnings if necessary, some repos from universities have expired certs over time
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class PucGoiasScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "PUC GOIÁS"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional e Direito à Cidade"
        self.base_url = "https://tede2.pucgoias.edu.br"
        self.collection_url = "https://tede2.pucgoias.edu.br/handle/tede/2085"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    # ------------------------------------------------------------------ #
    #  Utilities                                                         #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _clean_filename(filename: str) -> str:
        """Remove special characters from a filename."""
        return "".join(
            c for c in filename if c.isalpha() or c.isdigit() or c == " "
        ).rstrip().replace(" ", "_")

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        """Download a PDF file and return the local path, or None on failure."""
        if not url:
            return None
        try:
            filename = f"{self._clean_filename(title)}.pdf"
            filepath = os.path.join(self.download_dir, filename)

            if os.path.exists(filepath):
                return filepath

            response = requests.get(url, stream=True, verify=False, timeout=60)
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                return filepath
            return None
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
            return None

    # ------------------------------------------------------------------ #
    #  Link & Title discovery                                            #
    # ------------------------------------------------------------------ #

    def _get_items_from_collection(self, existing_titles: set) -> List[Dict[str, str]]:
        """
        Crawl the collection describing pages and extract both link and title,
        so we can proactively ignore items whose title is already scraped.
        """
        items: List[Dict[str, str]] = []
        offset = 0
        page_size = 20  # DSpace standard offset pagination

        while True:
            url = f"{self.collection_url}?offset={offset}"
            print(f"Buscando itens na página com offset={offset}...")

            try:
                resp = requests.get(url, timeout=30, verify=False)
                resp.raise_for_status()
            except Exception as e:
                print(f"Erro ao acessar listagem ({url}): {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")
            
            # The list of contents is typically located inside a table with class "table"
            table = soup.find("table", class_="table")
            if not table:
                print("Tabela principal de itens não encontrada, fim da paginação.")
                break

            new_items = []
            rows = table.find_all("tr")
            for row in rows:
                # Based on the HTML, titles and links are into a `<td headers="t3">`
                # Let's search inside td elements with headers="t3"
                td_title = row.find("td", headers="t3")
                if not td_title:
                    continue
                
                a_tag = td_title.find("a")
                if not a_tag:
                    continue
                
                title = a_tag.get_text(strip=True)
                href = a_tag.get("href", "")
                
                if not href.startswith("http"):
                    href = f"{self.base_url}{href}"
                
                # Check for duplicates prematurely 
                if title.lower() in existing_titles:
                    continue

                if href and title:
                    new_items.append({"title": title, "link": href})
                    existing_titles.add(title.lower()) # Prevents double addition in same run if duplicate in UI

            if not new_items:
                # Test whether it's truly empty because of offset limits or just because all are already in
                # We can check if "Próximo" link exists to continue or break
                pass

            items.extend(new_items)
            print(f"  → {len(new_items)} links inéditos encontrados nesta página (total extraído: {len(items)})")

            # Check if there is a "Próximo" / next page link
            next_link_found = False
            for a in soup.find_all("a"):
                text = a.get_text(strip=True).lower()
                if "próximo" in text or "next" in text:
                    href = a.get("href", "")
                    if f"offset={offset + page_size}" in href:
                        next_link_found = True
                        break

            if not next_link_found:
                break
            offset += page_size

        return items

    # ------------------------------------------------------------------ #
    #  Detail extraction                                                 #
    # ------------------------------------------------------------------ #

    def _extract_details(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Fetch a single publication page and extract all relevant metadata
        from the DSpace itemDisplayTable.
        """
        try:
            resp = requests.get(url, timeout=30, verify=False)
            resp.raise_for_status()
        except Exception as e:
            print(f"Erro ao acessar {url}: {e}")
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        # Default values matching the Publication model
        dados: Dict[str, Any] = {
            "tipo_documento": None,
            "autor": None,
            "titulo": None,
            "orientador": None,
            "coorientador": "N/A",
            "assuntos": None,
            "autores_secundarios": "",
            "link_pdf": None,
            "palavras_chave": None,
            "fonte_url": url,
            "ano": None,
            "caminho_local": None,
            "resumo": None,
            "referencia": None,
        }

        table = soup.find("table", class_="itemDisplayTable")
        if not table:
            print(f"Tabela de metadados não encontrada em {url}")
            return None

        for row in table.find_all("tr"):
            label_td = row.find("td", class_="metadataFieldLabel")
            value_td = row.find("td", class_="metadataFieldValue")
            if not label_td or not value_td:
                continue

            label = label_td.get_text(strip=True).lower()
            field = None
            
            if "título" in label and "alternativo" not in label and "outro" not in label:
                field = "titulo"
            elif "resumo" in label:
                field = "resumo"
            elif "data" in label:
                field = "ano"
            elif "tipo de documento" in label or "tipo de obra" in label:
                field = "tipo_documento"
            elif "assunto" in label:
                field = "assuntos"
            elif "palavra" in label: # palavras-chave
                field = "palavras_chave"
            elif "coorientador" in label:
                field = "coorientador"
            elif "orientador" in label:
                field = "orientador"
            elif "autor" in label:
                field = "autor"

            if not field:
                continue

            # Extracts author
            if field in ["autor", "orientador", "coorientador"]:
                author_tag = value_td.find("a", class_="author")
                raw = author_tag.get_text(strip=True) if author_tag else value_td.get_text(strip=True)
                dados[field] = self.normalize_author_name(raw)

            # Year
            elif field == "ano":
                year_match = re.search(r"\d{4}", value_td.get_text(strip=True))
                if year_match:
                    dados["ano"] = int(year_match.group(0))

            # Subjects / Keywords
            elif field in ["assuntos", "palavras_chave"]:
                subjects = []
                # Usually separated by br or in distinct field values (in Dspace 4.2 it varies, let's treat children text)
                for content in value_td.children:
                    text = content.string if hasattr(content, "string") and content.string else ""
                    text = text.strip() if text else ""
                    if text:
                        subjects.append(text)
                
                if not subjects:
                    subjects = [s.strip() for s in value_td.get_text(separator="|").split("|") if s.strip()]
                
                res_text = ", ".join(subjects)
                res_text = self.normalize_keywords(res_text)
                # Keep both filled just in case words come in "Assuntos" instead of "Palavras-chave"
                if not dados["assuntos"]:
                    dados["assuntos"] = res_text
                if not dados["palavras_chave"]:
                    dados["palavras_chave"] = res_text

            # Text fields (Title, Summary, Type)
            else:
                val = value_td.get_text(strip=True)
                if field == "tipo_documento":
                    if "Disserta" in val or "Mestrado" in val:
                        dados[field] = "Dissertação"
                    elif "Tese" in val or "Doutorado" in val:
                        dados[field] = "Tese"
                    else:
                        if not dados[field]:
                            dados[field] = val
                else:
                    # Do not overwrite if we already established it (prevents English title/summary from overwriting original)
                    if not dados[field]:
                        dados[field] = val

        # PDF Link Extraction
        # Look for the bitstream format common in DSpace under "panel" or overall links
        # `<a href="/bitstream/handle/tede/.../file.pdf?sequence=1&isAllowed=y">`
        # In the collection page we saw `<a>` ending with `.pdf`. So we check bitstream or .pdf
        pdf_candidate = soup.find("a", href=lambda h: h and ("bitstream" in h.lower() or ".pdf" in h.lower() and "/handle/" in h.lower()))
        if pdf_candidate:
            pdf_href = pdf_candidate.get("href", "")
            if not pdf_href.startswith("http"):
                pdf_href = f"{self.base_url}{pdf_href}"
            dados["link_pdf"] = pdf_href

            # Trigger Download PDF
            if dados["titulo"]:
                print(f"Baixando PDF: {dados['titulo']}")
                dados["caminho_local"] = self.download_pdf(pdf_href, dados["titulo"])

        # Construct reference
        if dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                name_parts = dados["autor"].split()
                if name_parts:
                    surname = name_parts[-1].upper()
                    first_names = " ".join(name_parts[:-1])
                    dados["referencia"] = f"{surname}, {first_names}. {dados['titulo']} {dados['ano']}."
            except Exception:
                pass

        if not dados.get("tipo_documento"):
            dados["tipo_documento"] = "Dissertação"

        return dados

    # ------------------------------------------------------------------ #
    #  Main flow                                                        #
    # ------------------------------------------------------------------ #

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        """
        Execute the full scraping pipeline.
        existing_urls typically is used but here we will pass existing Titles since
        Dspace urls might have slightly different ids mappings sometimes, but
        for robustness we reuse the set given. Usually existing_urls actually 
        matches the db's existing _titles_ according to BaseScraper common uses,
        but we rename locally to existing_titles for clarity during parsing.
        """
        print(f"\n{'='*60}")
        print(f"  PUC GOIÁS Scraper — Iniciando")
        print(f"{'='*60}\n")
        
        # In current context, existing_urls represents existing titles passed from main.py 
        # (It's a common pattern in your scrapers)
        existing_titles = existing_urls or set()
        existing_titles_lower = {str(t).strip().lower() for t in existing_titles}

        new_items = self._get_items_from_collection(existing_titles_lower)

        print(f"Total de itens inéditos a buscar detalhes: {len(new_items)}.")

        results: List[Dict[str, Any]] = []
        for item in tqdm(new_items, desc="Processando itens"):
            link = item["link"]
            dados = self._extract_details(link)
            if dados:
                # Titles were pre-filtered, so we just append
                results.append(dados)
            
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas.")
        return results
