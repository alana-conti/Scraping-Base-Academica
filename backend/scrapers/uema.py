import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

# Suppress SSL warnings if necessary (UEMA might have cert issues as well)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UemaScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        # Usando os nomes exatos verificados no banco (IDs 19 e 20)
        self.university_name = "UEMA"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Socioespacial e Regional"
        self.base_url = "https://repositorio.uema.br/handle/123456789/"
        self.collection_url = "https://repositorio.uema.br/handle/123456789/2179"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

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
            filename = f"UEMA_{self._clean_filename(title)}.pdf"
            filepath = os.path.join(self.download_dir, filename)

            if os.path.exists(filepath):
                return filepath

            response = requests.get(url, stream=True, verify=False, timeout=60)
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    f.write(response.content)
                return filepath
            return None
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
            return None

    def _get_item_links(self, collection_url: Optional[str] = None) -> List[str]:
        """
        Crawl the DSpace collection listing pages and return a list of
        absolute URLs for individual publication pages.
        """
        collection_url = collection_url or self.collection_url
        links: List[str] = []
        offset = 0
        page_size = 20  # DSpace default page size

        while True:
            # UEMA uses offset query param as seen in HTML example
            url = f"{collection_url}?offset={offset}"
            print(f"Buscando links na página com offset={offset}...")

            try:
                resp = requests.get(url, timeout=30, verify=False)
                resp.raise_for_status()
            except Exception as e:
                print(f"Erro ao acessar listagem ({url}): {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")

            # DSpace lists items as links inside the collection listing table
            # Based on HTML: href="/handle/123456789/5730"
            item_anchors = soup.select('table[summary="This table browses all dspace content"] td[headers="t2"] a[href*="/handle/123456789/"]')

            new_links = []
            for a in item_anchors:
                href = a.get("href", "")
                # Normalize link
                if not href.startswith("http"):
                    href = f"https://repositorio.uema.br{href}"
                
                # Filter item pages (usually numeric suffix)
                match = re.search(r"/handle/123456789/(\d+)$", href)
                if match:
                    item_id = match.group(1)
                    # Skip the collection ID itself (2179)
                    if item_id == "2179":
                        continue
                    if href not in links:
                        new_links.append(href)

            if not new_links:
                print("Nenhum novo link encontrado, fim da paginação.")
                break

            links.extend(new_links)
            print(f"  → {len(new_links)} links encontrados (total: {len(links)})")

            # Check if there is a "next" page link (Próximo >)
            next_link = soup.find('a', string=re.compile(r'Próximo', re.I))
            if not next_link:
                break
            offset += page_size

        return links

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

        # Label -> model field mapping
        label_map = {
            "Autor(es):":         "autor",
            "Título:":            "titulo",
            "Data do documento:": "ano",
            "Resumo:":            "resumo",
            "Tipo de obra:":      "tipo_documento",
            "Assunto:":           "assuntos",
            "Orientador(es):":    "orientador",
            "Coorientador(es):":  "coorientador",
            "Palavras-chave:":    "palavras_chave",
        }

        # Default values matching the Publication model
        dados: Dict[str, Any] = {
            "tipo_documento": "Dissertação", # Default for this collection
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
            # Try full metadata view if simple view is missing fields (DSpace common pattern)
            full_metadata_link = soup.find("a", href=re.compile(r"show=full"))
            if full_metadata_link:
                full_url = f"https://repositorio.uema.br{full_metadata_link.get('href')}"
                return self._extract_full_details(full_url, url)
            print(f"Tabela de metadados não encontrada em {url}")
            return None

        # Helper mapping for specific fields
        for row in table.find_all("tr"):
            label_td = row.find("td", class_="metadataFieldLabel")
            value_td = row.find("td", class_="metadataFieldValue")
            if not label_td or not value_td:
                continue

            label = label_td.get_text(strip=True).lower()
            text_value = value_td.get_text(strip=True)

            if "autor" in label:
                dados["autor"] = self.normalize_author_name(text_value)
            elif "título" in label or "title" in label:
                dados["titulo"] = text_value
            elif "orientador" in label or "orientadora" in label or "orientador(a)" in label or "advisor" in label:
                dados["orientador"] = self.normalize_author_name(text_value)
            elif "coorientador" in label or "coorientadora" in label:
                dados["coorientador"] = self.normalize_author_name(text_value)
            elif "data" in label or "date" in label:
                year_match = re.search(r"\d{4}", text_value)
                if year_match:
                    dados["ano"] = int(year_match.group(0))
            elif "assunto" in label or "keyword" in label or "palavras-chave" in label:
                # Use separator to avoid concatenation issues
                val = value_td.get_text(separator="; ", strip=True)
                norm = self.normalize_keywords(val)
                dados["assuntos"] = norm
                dados["palavras_chave"] = norm
            elif "resumo" in label or "abstract" in label:
                if not dados["resumo"] or len(text_value) > len(dados["resumo"]):
                    dados["resumo"] = text_value
            elif "tipo" in label:
                if "Disserta" in text_value or "Mestrado" in text_value:
                    dados["tipo_documento"] = "Dissertação"
                elif "Tese" in text_value or "Doutorado" in text_value:
                    dados["tipo_documento"] = "Tese"

        # PDF link logic
        pdf_panel = soup.select_one('div.item-files-container a[href*="/bitstream/"]') or \
                    soup.select_one('a[href*="/bitstream/"]')
        if pdf_panel:
            pdf_href = pdf_panel.get("href", "")
            if not pdf_href.startswith("http"):
                pdf_href = f"https://repositorio.uema.br{pdf_href}"
            dados["link_pdf"] = pdf_href

            # Download PDF (optional step based on project logic)
            if dados["titulo"]:
                print(f"Baixando PDF: {dados['titulo']}")
                dados["caminho_local"] = self.download_pdf(pdf_href, dados["titulo"])

        # Reference Build
        if dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                name_parts = dados["autor"].split()
                surname = name_parts[-1].upper()
                first_names = " ".join(name_parts[:-1])
                dados["referencia"] = f"{surname}, {first_names}. {dados['titulo']} ({dados['ano']})."
            except Exception:
                pass

        return dados

    def _extract_full_details(self, full_url: str, original_url: str) -> Optional[Dict[str, Any]]:
        """Fallback for full metadata view if simple view is too restricted."""
        try:
            resp = requests.get(full_url, timeout=30, verify=False)
            resp.raise_for_status()
        except Exception:
            return None
            
        soup = BeautifulSoup(resp.text, "html.parser")
        table = soup.find("table", class_="detailList")
        if not table:
            return None
            
        dados = {
            "tipo_documento": "Dissertação", # Default based on collection
            "autor": None,
            "titulo": None,
            "orientador": None,
            "coorientador": "N/A",
            "assuntos": None,
            "autores_secundarios": "",
            "link_pdf": None,
            "palavras_chave": None,
            "fonte_url": original_url,
            "ano": None,
            "caminho_local": None,
            "resumo": None,
            "referencia": None,
        }
        
        # Mapping for full DSpace metadata
        # dc.contributor.author -> autor
        # dc.title -> titulo
        # dc.date.issued -> ano
        # dc.description.abstract -> resumo
        # dc.subject -> assuntos/palavras_chave
        # dc.contributor.advisor -> orientador
        
        for row in table.find_all("tr"):
            label_td = row.find("td", class_="labelCell")
            value_td = row.find("td", class_="dataCell")
            if not label_td or not value_td:
                continue
                
            label = label_td.get_text(strip=True)
            val = value_td.get_text(strip=True)
            
            if label == "dc.contributor.author":
                dados["autor"] = self.normalize_author_name(val)
            elif label == "dc.title":
                dados["titulo"] = val
            elif label == "dc.date.issued":
                year_match = re.search(r"\d{4}", val)
                if year_match:
                    dados["ano"] = int(year_match.group(0))
            elif label == "dc.description.abstract":
                # UEMA might have multiple abstracts (pt/en), pick the largest or first
                if not dados["resumo"] or len(val) > len(dados["resumo"]):
                    dados["resumo"] = val
            elif label == "dc.subject":
                subjects = dados["assuntos"] or ""
                norm = self.normalize_keywords(val)
                if subjects:
                    subjects += "; " + norm
                else:
                    subjects = norm
                dados["assuntos"] = self.normalize_keywords(subjects)
                dados["palavras_chave"] = dados["assuntos"]
            elif "advisor" in label:
                dados["orientador"] = self.normalize_author_name(val)

        # PDF link logic in full view
        pdf_link = soup.select_one('a[href*="/bitstream/"]')
        if pdf_link:
            pdf_href = pdf_link.get("href", "")
            if not pdf_href.startswith("http"):
                pdf_href = f"https://repositorio.uema.br{pdf_href}"
            dados["link_pdf"] = pdf_href
            if dados["titulo"] and not dados["caminho_local"]:
                dados["caminho_local"] = self.download_pdf(pdf_href, dados["titulo"])

        # Reference Build
        if dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                name_parts = dados["autor"].split()
                surname = name_parts[-1].upper()
                first_names = " ".join(name_parts[:-1])
                dados["referencia"] = f"{surname}, {first_names}. {dados['titulo']} ({dados['ano']})."
            except Exception:
                pass
                
        return dados

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        """
        Execute the full scraping pipeline.
        """
        print(f"\n{'='*60}")
        print(f"  UEMA Scraper - Iniciando")
        print(f"{'='*60}\n")

        item_links = self._get_item_links()
        unique_links = list(set(item_links))
        existing_urls = existing_urls or set()

        # Filter out existing URLs
        new_links = [l for l in unique_links if l not in existing_urls]

        print(
            f"\nTotal encontrado: {len(unique_links)}. "
            f"Já existentes: {len(unique_links) - len(new_links)}. "
            f"Novos para processar: {len(new_links)}"
        )

        if not new_links:
            print("Nenhum item novo para coletar.")
            return []

        results: List[Dict[str, Any]] = []

        for link in tqdm(new_links, desc="Extraindo publicações"):
            dados = self._extract_details(link)
            if dados:
                results.append(dados)

        print(f"\nScraping concluído. {len(results)} publicações extraídas.")
        return results
