import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

# Suppress SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from .base import BaseScraper


class UftScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UFT"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional"
        self.base_url = "https://repositorio.uft.edu.br"
        # The user provided two URLs for UFT: Teses and Dissertações
        self.collection_urls = [
            "https://repositorio.uft.edu.br/handle/11612/1125",  # Teses
            "https://repositorio.uft.edu.br/handle/11612/51"    # Dissertações
        ]
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)
        
        # URLs to ignore during extraction as requested by the user
        self.ignored_urls = {
            "https://repositorio.uft.edu.br/handle/11612/7578"
            "https://repositorio.uft.edu.br/handle/11612/3746"
        }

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
            filename = f"UFT_{self._clean_filename(title)}.pdf"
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
        Crawl the DSpace collection listing pages and return a list of
        absolute URLs for individual publication pages.
        """
        links: List[str] = []
        offset = 0
        page_size = 20  # DSpace default page size

        while True:
            url = f"{collection_url}?offset={offset}"
            print(f"Buscando links na página (UFT) com offset={offset}...")

            try:
                resp = requests.get(url, timeout=30, verify=False)
                resp.raise_for_status()
            except Exception as e:
                print(f"Erro ao acessar listagem ({url}): {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")

            # UFT links have /handle/11612/XXXX
            # They are usually inside strong/a tags in the listings
            item_anchors = soup.select('table[summary="This table browses all dspace content"] a[href*="/handle/11612/"]')

            new_links = []
            for a in item_anchors:
                href = a.get("href", "")
                if "/handle/11612/" in href:
                    # Clean the href to get a base handle URL
                    # e.g. /handle/11612/8254
                    match = re.search(r"(/handle/11612/\d+)", href)
                    if match:
                        clean_href = match.group(1)
                        full_url = f"{self.base_url}{clean_href}"
                        
                        # Avoid adding the collection URL itself if it matches the pattern
                        if full_url in self.collection_urls:
                            continue
                            
                        if full_url not in links:
                            new_links.append(full_url)

            if not new_links:
                print("Nenhum novo link encontrado, fim da paginação.")
                break

            links.extend(new_links)
            print(f"  → {len(new_links)} links encontrados (total: {len(links)})")

            # Check for next page link
            next_link = soup.select_one(f'a[href*="offset={offset + page_size}"]')
            if not next_link:
                break
            offset += page_size

        return links

    # ------------------------------------------------------------------ #
    #  Detail extraction                                                  #
    # ------------------------------------------------------------------ #

    def _extract_details(self, url: str, forced_type: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Fetch a single publication page and extract all relevant metadata.
        We use mode=full to get standardized DC labels.
        """
        full_meta_url = f"{url}?mode=full"
        try:
            resp = requests.get(full_meta_url, timeout=30, verify=False)
            resp.raise_for_status()
        except Exception as e:
            print(f"Erro ao acessar {full_meta_url}: {e}")
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        # Mapping found via check_uft_labels.py
        label_map = {
            "dc.contributor.author":   "autor",
            "dc.title":                "titulo",
            "dc.date.issued":          "ano",
            "dc.description.resumo":   "resumo",
            "dc.description.abstract": "resumo_en",
            "dc.type":                 "tipo_documento",
            "dc.subject":              "assuntos",
            "dc.contributor.advisor":  "orientador",
            "dc.identifier.citation":  "referencia",
        }

        # Default values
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

        # Find the metadata table
        table = soup.find("table", class_="ds-includeSet-table")
        if not table:
            # Fallback to general table if specific class is missing
            table = soup.find("table", class_="table")
        
        if not table:
            print(f"Tabela de metadados não encontrada em {full_meta_url}")
            return None

        for row in table.find_all("tr"):
            cols = row.find_all("td")
            if len(cols) < 2:
                continue
            
            label = cols[0].get_text(strip=True)
            value = cols[1].get_text(strip=True)
            
            field = label_map.get(label)
            if not field:
                continue

            if field == "autor":
                dados["autor"] = self._invert_name(value)
            elif field == "orientador":
                dados["orientador"] = self._invert_name(value)
            elif field == "ano":
                year_match = re.search(r"\d{4}", value)
                if year_match:
                    dados["ano"] = int(year_match.group(0))
            elif field == "assuntos":
                # Splitting by semicolon as it's common in UFT DSpace 
                partes = [p.strip() for p in value.split(';') if p.strip()]
                
                if partes:
                    # Keep only the first half (usually PT keywords, avoiding EN repeat)
                    mid = len(partes) // 2
                    pt_subjects = partes[:mid] if mid > 0 else partes
                    texto_final = ", ".join(pt_subjects)
                    
                    if dados["assuntos"]:
                        dados["assuntos"] += f", {texto_final}"
                        dados["palavras_chave"] += f", {texto_final}"
                    else:
                        dados["assuntos"] = texto_final
                        dados["palavras_chave"] = texto_final
                elif value:
                    # Fallback for single value
                    if dados["assuntos"]:
                        dados["assuntos"] += f", {value}"
                        dados["palavras_chave"] += f", {value}"
                    else:
                        dados["assuntos"] = value
                        dados["palavras_chave"] = value

            elif field == "tipo_documento":
                # Only use metadata if forced_type is not provided
                if not forced_type:
                    if "Disserta" in value:
                        dados["tipo_documento"] = "Dissertação"
                    elif "Tese" in value:
                        dados["tipo_documento"] = "Tese"
                    else:
                        dados["tipo_documento"] = value
            elif field == "resumo":
                dados["resumo"] = value
            elif field == "resumo_en":
                # Prefer Portuguese summary if available, else English
                if not dados["resumo"]:
                    dados["resumo"] = value
            elif field == "titulo":
                dados["titulo"] = value
            else:
                dados[field] = value

        # Metadata can have multiple entries for the same label (e.g. subjects)
        # BeautifulSoup find_all helps, but label_map.get(label) inside the loop works too.

        # --- PDF link ---
        # UFT (DSpace 6.3) uses /bitstream/XXXXX/.../*.pdf
        pdf_link_element = soup.find('a', href=lambda h: h and h.lower().endswith('.pdf') and '/bitstream/' in h)
        
        if pdf_link_element:
            pdf_href = pdf_link_element.get("href", "")
            if not pdf_href.startswith("http"):
                pdf_href = f"{self.base_url}{pdf_href}"
            dados["link_pdf"] = pdf_href

            # Download PDF
            if dados["titulo"]:
                print(f"Baixando PDF (UFT): {dados['titulo']}")
                dados["caminho_local"] = self.download_pdf(pdf_href, dados["titulo"])

        # --- Fallback for Reference ---
        if not dados["referencia"] and dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                name_parts = dados["autor"].split()
                surname = name_parts[-1].upper()
                first_names = " ".join(name_parts[:-1])
                dados["referencia"] = f"{surname}, {first_names}. {dados['titulo']} {dados['ano']}."
            except Exception:
                pass

        # --- Enforce Type if Provided ---
        if forced_type:
            dados["tipo_documento"] = forced_type

        return dados

    # ------------------------------------------------------------------ #
    #  Main entry point                                                   #
    # ------------------------------------------------------------------ #

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        """
        Execute the full scraping pipeline for UFT.
        """
        print(f"\n{'='*60}")
        print(f"  UFT Scraper — Iniciando")
        print(f"{'='*60}\n")

        # Map collection URLs to specific types
        type_mapping = {
            "https://repositorio.uft.edu.br/handle/11612/1125": "Tese",
            "https://repositorio.uft.edu.br/handle/11612/51": "Dissertação"
        }

        links_with_type: Dict[str, str] = {}
        for coll_url, doc_type in type_mapping.items():
            links = self._get_item_links(coll_url)
            for link in links:
                links_with_type[link] = doc_type
            
        existing_urls = existing_urls or set()

        # Filter out existing URLs and ignored URLs
        new_links = [l for l in links_with_type.keys() if l not in existing_urls and l not in self.ignored_urls]

        print(
            f"\nTotal encontrado: {len(links_with_type)}. "
            f"Já existentes: {len(links_with_type) - len(new_links)}. "
            f"Novos para processar: {len(new_links)}"
        )

        if not new_links:
            print("Nenhum item novo para coletar na UFT.")
            return []

        results: List[Dict[str, Any]] = []

        for link in tqdm(new_links, desc="Extraindo publicações UFT"):
            doc_type = links_with_type.get(link)
            dados = self._extract_details(link, forced_type=doc_type)
            if dados:
                results.append(dados)

        print(f"\nScraping UFT concluído. {len(results)} publicações extraídas.")
        return results
