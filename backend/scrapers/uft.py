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
        
        # URLs to ignore as requested
        self.ignored_urls = {
            "https://repositorio.uft.edu.br/handle/11612/7578",
            "https://repositorio.uft.edu.br/handle/11612/3746"
        }

    @staticmethod
    def _clean_filename(filename: str) -> str:
        return "".join(c for c in filename if c.isalnum() or c == " ").strip().replace(" ", "_")

    @staticmethod
    def _invert_name(name: str) -> str:
        raw = re.sub(r"[0-9\-\.]", "", name).strip()
        if "," in raw:
            parts = raw.split(",", 1)
            return f"{parts[1].strip()} {parts[0].strip()}"
        return raw

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            filename = f"UFT_{self._clean_filename(title)}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            if os.path.exists(filepath): return filepath
            response = requests.get(url, stream=True, verify=False, timeout=60)
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    f.write(response.content)
                return filepath
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
        return None

    def _get_item_links(self) -> List[str]:
        all_links = []
        for coll_url in self.collection_urls:
            offset = 0
            page_size = 20
            while True:
                url = f"{coll_url}?offset={offset}"
                try:
                    resp = requests.get(url, timeout=30, verify=False)
                    resp.raise_for_status()
                    soup = BeautifulSoup(resp.text, "html.parser")
                    item_anchors = soup.select('table[summary="This table browses all dspace content"] a[href*="/handle/11612/"]')
                    new_links = []
                    for a in item_anchors:
                        href = a.get("href", "")
                        match = re.search(r"(/handle/11612/\d+)", href)
                        if match:
                            full_url = f"{self.base_url}{match.group(1)}"
                            if full_url not in self.collection_urls and full_url not in all_links:
                                new_links.append(full_url)
                    if not new_links: break
                    all_links.extend(new_links)
                    next_link = soup.select_one(f'a[href*="offset={offset + page_size}"]')
                    if not next_link: break
                    offset += page_size
                except: break
        return list(set(all_links))

    def _extract_details(self, url: str) -> Optional[Dict[str, Any]]:
        full_meta_url = f"{url}?mode=full"
        try:
            resp = requests.get(full_meta_url, timeout=30, verify=False)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
        except: return None

        label_map = {
            "dc.contributor.author": "autor",
            "dc.title": "titulo",
            "dc.date.issued": "ano",
            "dc.description.resumo": "resumo",
            "dc.description.abstract": "resumo_en",
            "dc.type": "tipo_documento",
            "dc.subject": "assuntos",
            "dc.contributor.advisor": "orientador",
            "dc.identifier.citation": "referencia",
        }

        dados = {
            "tipo_documento": None, "autor": None, "titulo": None, "orientador": None,
            "coorientador": "N/A", "assuntos": None, "autores_secundarios": "",
            "link_pdf": None, "palavras_chave": None, "fonte_url": url, "ano": None,
            "caminho_local": None, "resumo": None, "referencia": None,
        }

        table = soup.find("table", class_="ds-includeSet-table") or soup.find("table", class_="table")
        if not table: return None

        for row in table.find_all("tr"):
            cols = row.find_all("td")
            if len(cols) < 2: continue
            label, value = cols[0].get_text(strip=True), cols[1].get_text(strip=True)
            field = label_map.get(label)
            if not field: continue

            if field == "autor": dados["autor"] = self._invert_name(value)
            elif field == "orientador": dados["orientador"] = self._invert_name(value)
            elif field == "ano":
                match = re.search(r"\d{4}", value)
                if match: dados["ano"] = int(match.group(0))
            elif field == "assuntos":
                partes = [p.strip() for p in value.split(';') if p.strip()]
                texto_final = ", ".join(partes)
                if dados["assuntos"]:
                    dados["assuntos"] += f", {texto_final}"
                    dados["palavras_chave"] += f", {texto_final}"
                else:
                    dados["assuntos"] = texto_final
                    dados["palavras_chave"] = texto_final
            elif field == "tipo_documento":
                if "Disserta" in value: dados["tipo_documento"] = "Dissertação"
                elif "Tese" in value: dados["tipo_documento"] = "Tese"
                else: dados["tipo_documento"] = value
            elif field == "resumo": dados["resumo"] = value
            elif field == "resumo_en" and not dados["resumo"]: dados["resumo"] = value
            elif field == "titulo": dados["titulo"] = value

        pdf_link = soup.find('a', href=lambda h: h and h.lower().endswith('.pdf') and '/bitstream/' in h)
        if pdf_link:
            href = pdf_link.get("href", "")
            if not href.startswith("http"): href = f"{self.base_url}{href}"
            dados["link_pdf"] = href
            if dados["titulo"]: dados["caminho_local"] = self.download_pdf(href, dados["titulo"])

        if not dados["referencia"] and dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                parts = dados["autor"].split()
                dados["referencia"] = f"{parts[-1].upper()}, {' '.join(parts[:-1])}. {dados['titulo']} {dados['ano']}."
            except: pass

        return dados

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UFT Scraper — Iniciando\n{'='*60}\n")
        all_links = self._get_item_links()
        existing_urls = existing_urls or set()
        print(f"Total links encontrados: {len(all_links)}. Verificando novos títulos...")
        results = []
        for link in tqdm(all_links, desc="Processando"):
            if link in self.ignored_urls: continue
            dados = self._extract_details(link)
            if dados and dados.get("titulo"):
                title_norm = dados["titulo"].strip().lower()
                if title_norm in existing_urls: continue
                results.append(dados)
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas.")
        return results
