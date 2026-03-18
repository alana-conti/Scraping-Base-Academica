import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

# Suppress SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UtfprScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UTFPR"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional"
        self.base_url = "https://repositorio.utfpr.edu.br"
        # Map collection handles to their document types
        self.collection_map = {
            "https://repositorio.utfpr.edu.br/jspui/handle/1/2125": "Dissertação",
            "https://repositorio.utfpr.edu.br/jspui/handle/1/4325": "Tese"
        }
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    # ------------------------------------------------------------------ #
    #  Utilities                                                          #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _clean_filename(filename: str) -> str:
        """Remove special characters from a filename."""
        return "".join(
            c for c in filename if c.isalpha() or c.isdigit() or c == " "
        ).rstrip().replace(" ", "_")

    @staticmethod
    def _invert_name(name: str) -> str:
        """Convert 'Sobrenome, Nome' → 'Nome Sobrenome'."""
        raw = re.sub(r"[0-9\-\.]", "", name).strip()
        if "," in raw:
            parts = raw.split(",", 1)
            return f"{parts[1].strip()} {parts[0].strip()}"
        return raw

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
                    f.write(response.content)
                return filepath
            return None
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
            return None

    # ------------------------------------------------------------------ #
    #  Link discovery                                                     #
    # ------------------------------------------------------------------ #

    def _get_item_links(self, collection_url: str) -> List[str]:
        """
        Crawl the UTFPR DSpace collection listing pages and return a list of
        absolute URLs for individual publication pages.
        """
        links: List[str] = []
        offset = 0
        page_size = 20

        while True:
            url = f"{collection_url}?offset={offset}"
            print(f"Buscando links na página com offset={offset}...")

            try:
                resp = requests.get(url, timeout=30, verify=False)
                resp.raise_for_status()
            except Exception as e:
                print(f"Erro ao acessar listagem ({url}): {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")

            # UTFPR DSpace lists items in a table with links like /jspui/handle/1/XXXX
            item_anchors = soup.select('table[summary*="browses"] a[href*="/jspui/handle/1/"]')

            new_links_on_page = []
            for a in item_anchors:
                href = a.get("href", "")
                # Pattern: /jspui/handle/1/39165 (numeric suffix)
                # Ensure it's an item handle, not a generic browse link
                if re.search(r"/jspui/handle/1/\d+$", href):
                    full_url = f"{self.base_url}{href}"
                    if full_url not in links and full_url not in new_links_on_page:
                        new_links_on_page.append(full_url)

            if not new_links_on_page:
                print("Nenhum novo link encontrado, fim da paginação.")
                break

            links.extend(new_links_on_page)
            print(f"  → {len(new_links_on_page)} links encontrados (total: {len(links)})")

            # Check if there is a "next" page link
            # UTFPR uses <a href="/jspui/handle/1/2125?offset=20">Próximo ></a>
            # Based on view-source: <a href="/jspui/handle/1/2125?offset=20">Próximo &gt;</a>
            next_link = soup.select_one(f'a[href*="offset={offset + page_size}"]')
            if not next_link:
                break
            offset += page_size

        return links

    # ------------------------------------------------------------------ #
    #  Detail extraction                                                  #
    # ------------------------------------------------------------------ #

    def _extract_details(self, url: str, doc_type: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Fetch a single publication page and extract all relevant metadata.
        """
        try:
            resp = requests.get(url, timeout=30, verify=False)
            resp.raise_for_status()
        except Exception as e:
            print(f"Erro ao acessar {url}: {e}")
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        # Label → model field mapping (Same as UNISC)
        label_map = {
            "Autor(es):":         "autor",
            "Título:":            "titulo",
            "Data do documento:": "ano",
            "Resumo:":            "resumo",
            "Tipo de obra:":      "tipo_documento",
            "Assunto:":           "assuntos",
            "Palavras-chave:":    "assuntos",
            "Orientador(es):":    "orientador",
            "Coorientador(es):":  "coorientador",
        }

        dados: Dict[str, Any] = {
            "tipo_documento": doc_type,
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
            # Fallback for different DSpace versions/themes if necessary
            # For now, sticking with itemDisplayTable pattern
            print(f"Tabela de metadados não encontrada em {url}")
            return None

        for row in table.find_all("tr"):
            label_td = row.find("td", class_="metadataFieldLabel")
            value_td = row.find("td", class_="metadataFieldValue")
            if not label_td or not value_td:
                continue

            label = label_td.get_text(strip=True)
            field = label_map.get(label)
            if not field:
                continue

            if field == "autor":
                author_tag = value_td.find("a", class_="author")
                raw = author_tag.get_text(strip=True) if author_tag else value_td.get_text(strip=True)
                dados["autor"] = self._invert_name(raw)

            elif field == "orientador":
                orient_tag = value_td.find("a", class_="author")
                raw = orient_tag.get_text(strip=True) if orient_tag else value_td.get_text(strip=True)
                dados["orientador"] = self._invert_name(raw)

            elif field == "coorientador":
                coorient_tag = value_td.find("a", class_="author")
                raw = coorient_tag.get_text(strip=True) if coorient_tag else value_td.get_text(strip=True)
                dados["coorientador"] = self._invert_name(raw)

            elif field == "ano":
                year_match = re.search(r"\d{4}", value_td.get_text(strip=True))
                if year_match:
                    dados["ano"] = int(year_match.group(0))

            elif field == "assuntos":
                # Extraction logic for UTFPR: Keywords are often one per line
                # We extract all text nodes and then filter
                raw_text = value_td.get_text(separator="\n", strip=True)
                lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
                
                if lines:
                    # UTFPR presents PT first, then EN. We keep only the first half.
                    mid = len(lines) // 2
                    # If there's only 1 subject, mid will be 0, so we use max(1, mid)
                    pt_subjects = lines[:mid] if mid > 0 else lines
                    res_text = ", ".join(pt_subjects)
                    dados["assuntos"] = res_text
                    dados["palavras_chave"] = res_text
                else:
                    dados["assuntos"] = ""
                    dados["palavras_chave"] = ""

            else:
                if field == "tipo_documento":
                    # Only set if not already provided by collection mapping
                    if not dados["tipo_documento"]:
                        val = value_td.get_text(strip=True)
                        if "Disserta" in val or "Mestrado" in val:
                            dados[field] = "Dissertação"
                        elif "Tese" in val or "Doutorado" in val:
                            dados[field] = "Tese"
                        else:
                            dados[field] = val
                else:
                    dados[field] = value_td.get_text(strip=True)

        # --- PDF link ---
        # Look for the bitstream links in the typical DSpace panel
        pdf_panel = soup.select_one('div.panel a[href*="bitstream"]')
        if pdf_panel:
            pdf_href = pdf_panel.get("href", "")
            if not pdf_href.startswith("http"):
                pdf_href = f"{self.base_url}{pdf_href}"
            dados["link_pdf"] = pdf_href

            # Download PDF
            if dados["titulo"]:
                print(f"Baixando PDF: {dados['titulo']}")
                dados["caminho_local"] = self.download_pdf(pdf_href, dados["titulo"])

        # --- Build reference ---
        if dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                name_parts = dados["autor"].split()
                if name_parts:
                    surname = name_parts[-1].upper()
                    first_names = " ".join(name_parts[:-1])
                    dados["referencia"] = f"{surname}, {first_names}. {dados['titulo']} {dados['ano']}."
            except Exception:
                pass

        return dados

    # ------------------------------------------------------------------ #
    #  Main entry point                                                   #
    # ------------------------------------------------------------------ #

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}")
        print(f"  UTFPR Scraper — Iniciando")
        print(f"{'='*60}\n")

        item_links = []
        for coll_url, doc_type in self.collection_map.items():
            links = self._get_item_links(coll_url)
            for link in links:
                item_links.append((link, doc_type)) # Store link and its associated type

        # Use a set to ensure unique links, but we need to preserve the doc_type for each
        # A dictionary can map unique links to their doc_type
        unique_links_with_type = {}
        for link, doc_type in item_links:
            if link not in unique_links_with_type:
                unique_links_with_type[link] = doc_type
        
        existing_urls = existing_urls or set()

        print(f"Total links encontrados: {len(unique_links_with_type)}. Verificando novos títulos...")

        results: List[Dict[str, Any]] = []
        for link, doc_type in tqdm(unique_links_with_type.items(), desc="Processando"):
            dados = self._extract_details(link, doc_type=doc_type) # Pass doc_type
            if dados and dados.get("titulo"):
                title_norm = dados["titulo"].strip().lower()
                if title_norm in existing_urls:
                    continue
                results.append(dados)

        print(f"\nScraping concluído. {len(results)} novas publicações extraídas.")
        return results
