import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

# Suppress SSL warnings (UNISC repository has certificate issues)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from .base import BaseScraper


class UniscScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UNISC"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional"
        self.base_url = "https://repositorio.unisc.br/jspui/handle/11624/"
        self.collection_url = "https://repositorio.unisc.br/jspui/handle/11624/145"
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
            url = f"{collection_url}?offset={offset}"
            print(f"Buscando links na página com offset={offset}...")

            try:
                resp = requests.get(url, timeout=30, verify=False)
                resp.raise_for_status()
            except Exception as e:
                print(f"Erro ao acessar listagem ({url}): {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")

            # DSpace lists items as links inside the main content area
            # Pattern: /jspui/handle/11624/XXXX
            item_anchors = soup.select('a[href*="/jspui/handle/11624/"]')

            new_links = []
            for a in item_anchors:
                href = a.get("href", "")
                # Filter to item pages only (numeric suffix), skip collection pages
                match = re.search(r"/jspui/handle/11624/(\d+)", href)
                if match:
                    item_id = match.group(1)
                    # Skip known collection handles (e.g. 144, 145)
                    if int(item_id) <= 200:
                        continue
                    full_url = f"https://repositorio.unisc.br/jspui/handle/11624/{item_id}"
                    if full_url not in links:
                        new_links.append(full_url)

            if not new_links:
                print("Nenhum novo link encontrado, fim da paginação.")
                break

            links.extend(new_links)
            print(f"  → {len(new_links)} links encontrados (total: {len(links)})")

            # Check if there is a "next" page link
            next_link = soup.select_one(f'a[href*="offset={offset + page_size}"]')
            if not next_link:
                break
            offset += page_size

        return links

    # ------------------------------------------------------------------ #
    #  Detail extraction                                                  #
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

        # Label → model field mapping
        label_map = {
            "Autor(es):":         "autor",
            "Título:":            "titulo",
            "Data do documento:": "ano",
            "Resumo:":            "resumo",
            "Tipo de obra:":      "tipo_documento",
            "Assunto:":           "assuntos",
            "Orientador(es):":    "orientador",
            "Coorientador(es):":  "coorientador",
        }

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

            label = label_td.get_text(strip=True)
            field = label_map.get(label)
            if not field:
                continue

            # --- Autor ---
            if field == "autor":
                author_tag = value_td.find("a", class_="author")
                raw = author_tag.get_text(strip=True) if author_tag else value_td.get_text(strip=True)
                dados["autor"] = self._invert_name(raw)

            # --- Orientador ---
            elif field == "orientador":
                orient_tag = value_td.find("a", class_="author")
                raw = orient_tag.get_text(strip=True) if orient_tag else value_td.get_text(strip=True)
                dados["orientador"] = self._invert_name(raw)

            # --- Coorientador ---
            elif field == "coorientador":
                coorient_tag = value_td.find("a", class_="author")
                raw = coorient_tag.get_text(strip=True) if coorient_tag else value_td.get_text(strip=True)
                dados["coorientador"] = self._invert_name(raw)

            # --- Ano ---
            elif field == "ano":
                year_match = re.search(r"\d{4}", value_td.get_text(strip=True))
                if year_match:
                    dados["ano"] = int(year_match.group(0))

            # --- Assuntos (multiple values separated by <br>) ---
            elif field == "assuntos":
                # Each subject is separated by <br> tags
                subjects = []
                for content in value_td.children:
                    text = content.string if hasattr(content, "string") and content.string else ""
                    text = text.strip() if text else ""
                    if text:
                        subjects.append(text)
                if not subjects:
                    # Fallback: split the full text
                    subjects = [s.strip() for s in value_td.get_text(separator="|").split("|") if s.strip()]
                res_text = ", ".join(subjects)
                dados["assuntos"] = res_text
                dados["palavras_chave"] = res_text

            # --- All other text fields (titulo, resumo, tipo_documento) ---
            else:
                if field == "tipo_documento":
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
        pdf_panel = soup.select_one('div.panel a[href*="bitstream"]')
        if pdf_panel:
            pdf_href = pdf_panel.get("href", "")
            if not pdf_href.startswith("http"):
                pdf_href = f"https://repositorio.unisc.br{pdf_href}"
            dados["link_pdf"] = pdf_href

            # Download PDF
            if dados["titulo"]:
                print(f"Baixando PDF: {dados['titulo']}")
                dados["caminho_local"] = self.download_pdf(pdf_href, dados["titulo"])

        # --- Build reference ---
        if dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                name_parts = dados["autor"].split()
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
        """
        Execute the full scraping pipeline:
        1. Discover item links and titles from the collection listing
        2. Filter out already-scraped Titles
        3. Extract details from each new publication
        """
        print(f"\n{'='*60}")
        print(f"  UNISC Scraper — Iniciando")
        print(f"{'='*60}\n")

        # Note: _get_item_links currently only returns URLs. 
        # For efficiency, we should ideally extract titles here too.
        # But to be safe and follow user request, we'll extract details and skip if title exists.
        
        item_links = self._get_item_links()
        unique_links = list(set(item_links))
        existing_urls = existing_urls or set()

        print(f"Total links encontrados: {len(unique_links)}. Verificando novos títulos...")

        results: List[Dict[str, Any]] = []
        for link in tqdm(unique_links, desc="Processando"):
            # We must visit the page to get the title first (less efficient but correct for Title-based)
            # A better optimization would be to extract title from the listing anchor text.
            dados = self._extract_details(link)
            if dados and dados.get("titulo"):
                title_norm = dados["titulo"].strip().lower()
                if title_norm in existing_urls:
                    continue
                results.append(dados)
            
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas.")
        return results
