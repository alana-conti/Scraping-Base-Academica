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

class UnioesteScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UNIOESTE"
        self.ppg_name = "Programa de Pós-Graduação em Desenvolvimento Regional e Agronegócio"
        self.base_url = "https://tede.unioeste.br"
        # Map collection handles to their document types
        self.collection_map = {
            "https://tede.unioeste.br/handle/tede/610": "Dissertação",
            "https://tede.unioeste.br/handle/tede/611": "Tese"
        }
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)
        self.headers = {"Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7"}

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

            response = requests.get(url, stream=True, verify=False, timeout=60, headers=self.headers)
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
        Crawl the UNIOESTE DSpace collection listing pages and return a list of
        absolute URLs for individual publication pages.
        """
        links: List[str] = []
        offset = 0
        page_size = 20

        while True:
            url = f"{collection_url}?offset={offset}"
            print(f"Buscando links na página com offset={offset}...")

            try:
                resp = requests.get(url, timeout=30, verify=False, headers=self.headers)
                resp.raise_for_status()
            except Exception as e:
                print(f"Erro ao acessar listagem ({url}): {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")

            # TEDE UNIOESTE lists items with anchor links containing handle/tede/
            item_anchors = soup.select('table a[href*="/handle/tede/"]')

            new_links_on_page = []
            for a in item_anchors:
                href = a.get("href", "")
                # Pattern: /handle/tede/8237 (numeric suffix)
                if re.search(r"/handle/tede/\d+$", href):
                    full_url = f"{self.base_url}{href}"
                    if full_url not in links and full_url not in new_links_on_page:
                        new_links_on_page.append(full_url)

            if not new_links_on_page:
                print("Nenhum novo link encontrado, fim da paginação.")
                break

            links.extend(new_links_on_page)
            print(f"  → {len(new_links_on_page)} links encontrados (total: {len(links)})")

            # Check if there is a "next" page link
            next_link = soup.select_one(f'a[href*="offset={offset + page_size}"]')
            if not next_link:
                break
            offset += page_size

        return links

    # ------------------------------------------------------------------ #
    #  Detail extraction                                                  #
    # ------------------------------------------------------------------ #

    def _extract_details(self, url: str, doc_type: Optional[str] = None, html_content: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Fetch a single publication page and extract all relevant metadata.
        If html_content is provided, parses it instead of making a network request.
        """
        try:
            if html_content:
                text = html_content
            else:
                resp = requests.get(url, timeout=30, verify=False, headers=self.headers)
                resp.raise_for_status()
                text = resp.text
        except Exception as e:
            print(f"Erro ao acessar {url}: {e}")
            return None

        soup = BeautifulSoup(text, "html.parser")

        dados: Dict[str, Any] = {
            "tipo_documento": doc_type,
            "autor": None,
            "titulo": None,
            "orientador": None,
            "coorientador": None,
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

        idioma_extraido = "por"
        orientadores_list = []
        coorientadores_list = []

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

            if label in ["Autor:", "Author:"]:
                author_tag = value_td.find("a", class_="author")
                raw = author_tag.get_text(strip=True) if author_tag else value_td.get_text(strip=True)
                if not dados["autor"] or label == "Autor:":
                    dados["autor"] = self._invert_name(raw)

            elif label in ["Título:", "Title:"]:
                if not dados["titulo"] or label == "Título:":
                    dados["titulo"] = value_td.get_text(strip=True)

            elif label in ["Primeiro orientador:", "Segundo orientador:", "Advisor:"]:
                orient_tag = value_td.find("a", class_="author")
                raw = orient_tag.get_text(strip=True) if orient_tag else value_td.get_text(strip=True)
                inverted = self._invert_name(raw)
                if inverted and inverted not in orientadores_list:
                    orientadores_list.append(inverted)
            
            elif label in ["Primeiro coorientador:", "Segundo coorientador:", "Co-advisor:"]:
                coorient_tag = value_td.find("a", class_="author")
                raw = coorient_tag.get_text(strip=True) if coorient_tag else value_td.get_text(strip=True)
                inverted = self._invert_name(raw)
                if inverted and inverted not in coorientadores_list:
                    coorientadores_list.append(inverted)

            elif label in ["Data de defesa:", "Issue Date:"]:
                year_match = re.search(r"\d{4}", value_td.get_text(strip=True))
                if year_match:
                    dados["ano"] = int(year_match.group(0))

            elif label in ["Resumo:", "Abstract:"]:
                if not dados["resumo"] or label == "Resumo:":
                    dados["resumo"] = value_td.get_text(strip=True)
                
            elif label in ["Tipo do documento:", "Document type:"]:
                if not dados["tipo_documento"]:
                    val = value_td.get_text(strip=True)
                    if "Disserta" in val or "Mestrado" in val:
                        dados["tipo_documento"] = "Dissertação"
                    elif "Tese" in val or "Doutorado" in val:
                        dados["tipo_documento"] = "Tese"
                    else:
                        dados["tipo_documento"] = val

            elif label in ["Idioma:", "Language:"]:
                idioma_extraido = value_td.get_text(strip=True)

            elif label in ["Palavras-chave:", "Keywords:"]:
                if not dados["palavras_chave"] or label == "Palavras-chave:":
                    # Extraction logic for words: half of them
                    raw_text = value_td.get_text(separator="\n", strip=True)
                    lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
                    
                    if lines:
                        mid = len(lines) // 2
                        pt_subjects = lines[:mid] if mid > 0 else lines
                        
                        cleaned_subjects = []
                        for subj in pt_subjects:
                            # Normalize separators
                            cleaned = re.sub(r'[,.]', ';', subj)
                            cleaned_subjects.append(cleaned)
                            
                        # Join with default semicolon and split again to clean multiple semicolons/spaces
                        res_text = "; ".join(cleaned_subjects)
                        # Clean multiple semicolons and extra spaces
                        res_text = '; '.join([x.strip() for x in res_text.split(';') if x.strip()])
                        
                        dados["assuntos"] = res_text
                        dados["palavras_chave"] = res_text
                    else:
                        dados["assuntos"] = ""
                        dados["palavras_chave"] = ""

        # Join orientadores
        if orientadores_list:
            dados["orientador"] = "; ".join(orientadores_list)
        
        # Join coorientadores
        if coorientadores_list:
            dados["coorientador"] = "; ".join(coorientadores_list)
        else:
            dados["coorientador"] = "N/A"

        # Título treatment based on Idioma
        if idioma_extraido != "por":
            if dados["titulo"]:
                dados["titulo"] = f"(ERRO) {dados['titulo']}"

        # --- PDF link ---
        pdf_panel = soup.select_one('div.panel a[href*="bitstream"]')
        if pdf_panel:
            pdf_href = pdf_panel.get("href", "")
            if not pdf_href.startswith("http"):
                pdf_href = f"{self.base_url}{pdf_href}"
            dados["link_pdf"] = pdf_href

            # In testing scenario (html_content not None), skip pdf download
            if not html_content and dados["titulo"]:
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
        print(f"  UNIOESTE Scraper — Iniciando")
        print(f"{'='*60}\n")

        link_to_type = {}
        for coll_url, doc_type in self.collection_map.items():
            links = self._get_item_links(coll_url)
            for link in links:
                if link not in link_to_type:
                    link_to_type[link] = doc_type
            
        unique_links = list(link_to_type.keys())
        existing_urls = existing_urls or set()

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
            doc_type = link_to_type.get(link)
            dados = self._extract_details(link, doc_type=doc_type)
            if dados:
                results.append(dados)

        print(f"\nScraping concluído. {len(results)} publicações extraídas.")
        return results
