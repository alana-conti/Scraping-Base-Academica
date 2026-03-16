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

class UFRJScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UFRJ"
        self.ppg_name = "Programa de Pós-graduação em Planejamento Urbano e Regional"
        self.base_url = "https://pantheon.ufrj.br"
        # Updated URL provided by the user
        self.collection_url = "https://pantheon.ufrj.br/handle/11422/1/browse?type=program&order=ASC&rpp=20&value=Programa+de+P%C3%B3s-Gradua%C3%A7%C3%A3o+em+Planejamento+Urbano+e+Regional"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    @staticmethod
    def _clean_filename(filename: str) -> str:
        """Remove special characters from a filename."""
        return "".join(
            c for c in filename if c.isalpha() or c.isdigit() or c == " "
        ).rstrip().replace(" ", "_")

    @staticmethod
    def _invert_name(name: str) -> str:
        """Convert 'Sobrenome, Nome' → 'Nome Sobrenome'."""
        if not name:
            return None
        name = re.sub(r"\(.*?\)", "", name)
        name = re.sub(r"\[.*?\]", "", name)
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

    def _get_item_links(self) -> List[str]:
        links: List[str] = []
        offset = 0
        # The URL already contains rpp=20, so we append offset
        
        while True:
            # Handle both formats: existing params or clean URL
            separator = "&" if "?" in self.collection_url else "?"
            url = f"{self.collection_url}{separator}offset={offset}"
            print(f"Buscando links na página com offset={offset}...")

            try:
                resp = requests.get(url, timeout=30, verify=False, cookies={"locale": "pt_BR"})
                resp.raise_for_status()
            except Exception as e:
                print(f"Erro ao acessar listagem ({url}): {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")
            
            # Flexible selector for item links typically found in DSpace browse/table listings
            # Matches links like /handle/11422/XXXXX and avoids browse/search links
            item_anchors = soup.select('table.table a[href^="/handle/11422/"]')
            
            new_links = []
            for a in item_anchors:
                href = a.get("href", "")
                # Avoid pagination/browse links that might match the prefix but aren't item handles
                # Valid handle format: /handle/11422/N (N is a number)
                if re.search(r"/handle/11422/\d+$", href):
                    full_url = f"{self.base_url}{href}"
                    if full_url not in links and full_url not in new_links:
                        new_links.append(full_url)

            if not new_links:
                break

            links.extend(new_links)
            print(f"  → {len(new_links)} links encontrados (total: {len(links)})")

            # Detect next page
            pagination_links = soup.select('a[href*="offset="]')
            next_offset = None
            for p_link in pagination_links:
                # DSpace next link usually has "Próximo" or ">"
                if "Próximo" in p_link.get_text() or ">" in p_link.get_text():
                    match = re.search(r"offset=(\d+)", p_link.get("href", ""))
                    if match:
                        val = int(match.group(1))
                        if val > offset:
                            next_offset = val
                            break
            
            if next_offset is not None:
                offset = next_offset
            else:
                break

        return links

    def _extract_details(self, url: str) -> Optional[Dict[str, Any]]:
        try:
            resp = requests.get(url, timeout=30, verify=False, cookies={"locale": "pt_BR"})
            resp.raise_for_status()
        except Exception as e:
            print(f"Erro ao acessar {url}: {e}")
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        label_map = {
            "autor(es)/inventor(es)":   "autor",
            "autor":                    "autor",
            "título":                    "titulo",
            "data de publicação":       "ano",
            "data do documento":        "ano",
            "resumo":                   "resumo",
            "tipo":                      "tipo_documento",
            "assunto":                   "assuntos",
            "palavras-chave":            "assuntos",
            "orientador":                "orientador",
            "coorientador":              "coorientador",
            "citação":                   "referencia",
            "title":                     "titulo",
            "author(s)/inventor(es)":   "autor",
            "author":                    "autor",
            "authors":                   "autor",
            "advisor":                   "orientador",
            "abstract":                  "resumo",
            "keywords":                  "assuntos",
            "issue date":                "ano",
            "citation":                  "referencia",
            "type":                      "tipo_documento",
            "subject cnpq":             "assuntos",
        }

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
        if table:
            for row in table.find_all("tr"):
                label_td = row.find("td", class_="metadataFieldLabel")
                value_td = row.find("td", class_="metadataFieldValue")
                if not label_td or not value_td:
                    continue

                label_text = label_td.get_text().replace('\xa0', ' ').strip().lower()
                if label_text.endswith(':'):
                    label_text = label_text[:-1].strip()
                
                field = label_map.get(label_text)
                if not field:
                    if "author" in label_text or "autor" in label_text: field = "autor"
                    elif "title" in label_text or "título" in label_text: field = "titulo"
                    elif "abstract" in label_text or "resumo" in label_text: field = "resumo"
                    else: continue

                if field in ["autor", "orientador", "coorientador"]:
                    raw_vals = [v.strip() for v in value_td.get_text(separator="|").split("|") if v.strip()]
                    inverted_vals = [self._invert_name(v) for v in raw_vals]
                    if inverted_vals:
                        if not dados[field] or len(inverted_vals) > 0:
                            dados[field] = ", ".join(inverted_vals)
                elif field == "ano":
                    match = re.search(r"\d{4}", value_td.get_text(strip=True))
                    if match:
                        dados["ano"] = int(match.group(0))
                elif field == "assuntos":
                    subjs = [s.strip() for s in value_td.get_text(separator="|").split("|") if s.strip()]
                    current = dados["assuntos"] or ""
                    new_text = ", ".join(subjs)
                    if current: dados["assuntos"] = f"{current}, {new_text}"
                    else: dados["assuntos"] = new_text
                    dados["palavras_chave"] = dados["assuntos"]
                elif field == "tipo_documento":
                    val = value_td.get_text(strip=True).lower()
                    if "disserta" in val or "master" in val: dados[field] = "Dissertação"
                    elif "tese" in val or "thesis" in val or "doctor" in val: dados[field] = "Tese"
                    else: dados[field] = val.capitalize()
                elif field == "resumo":
                    resumos = [r.strip() for r in value_td.get_text(separator="|").split("|") if len(r.strip()) > 30]
                    if resumos:
                        current_resumo = dados["resumo"]
                        new_resumo = sorted(resumos, key=len, reverse=True)[0]
                        if not current_resumo or len(new_resumo) > len(current_resumo):
                            dados["resumo"] = new_resumo
                else:
                    if not dados[field]:
                        dados[field] = value_td.get_text(strip=True)

        pdf_link = soup.select_one('a[href*="/bitstream/handle/"]')
        if not pdf_link:
             pdf_link = soup.find("a", string=re.compile(r"Visualizar/Abrir|View/Open", re.I))

        if pdf_link:
            href = pdf_link.get("href", "")
            if href and not href.startswith("http"):
                href = f"{self.base_url}{href}"
            dados["link_pdf"] = href
            if dados["titulo"] and not dados["caminho_local"]:
                dados["caminho_local"] = self.download_pdf(href, dados["titulo"])

        if not dados["referencia"] and dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                first_author = dados["autor"].split(",")[0].strip()
                name_parts = first_author.split()
                if name_parts:
                    surname = name_parts[-1].upper()
                    first_names = " ".join(name_parts[:-1])
                    dados["referencia"] = f"{surname}, {first_names}. {dados['titulo']} {dados['ano']}."
            except Exception: pass

        return dados

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}")
        print(f"  UFRJ Scraper — Iniciando")
        print(f"{'='*60}\n")

        item_links = self._get_item_links()
        unique_links = list(set(item_links))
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
            dados = self._extract_details(link)
            if dados and dados.get("titulo"):
                results.append(dados)
            else:
                print(f"Aviso: Falha na extração de metadados para {link}")

        print(f"\nScraping concluído. {len(results)} publicações extraídas.")
        return results
