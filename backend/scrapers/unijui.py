import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class UnijuiScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UNIJUÍ"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional"
        
        # O search engloba toda a coleção. DSpace 7.
        self.base_search_url = "https://bibliodigital.unijui.edu.br/collections/5594e6f7-e8c2-4406-88f2-1e5c734b0298/search"
        self.base_domain = "https://bibliodigital.unijui.edu.br"
        
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    @staticmethod
    def _clean_filename(filename: str) -> str:
        return "".join(c for c in filename if c.isalnum() or c == " ").strip().replace(" ", "_")

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            filename = f"UNIJUI_{self._clean_filename(title)}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
            # Se já foi baixado, retorne o caminho
            if os.path.exists(filepath):
                return filepath
                
            response = requests.get(url, stream=True, verify=False, timeout=60)
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk: f.write(chunk)
                return filepath
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
        return None

    def _get_item_links(self) -> List[str]:
        all_links = []
        page = 0
        
        # A busca SSR HTML padrão retorna vazio no requests para o DSpace 7, usamos a REST API nativa para paginação.
        api_search_base = "https://bibliodigital.unijui.edu.br:8443/server/api/discover/search/objects?scope=5594e6f7-e8c2-4406-88f2-1e5c734b0298&size=20"
        
        while True:
            url = f"{api_search_base}&page={page}"
            try:
                resp = requests.get(url, timeout=30, verify=False)
                resp.raise_for_status()
                data = resp.json()
                
                # O DSpace 7 retorna os links em _embedded.searchResult._embedded.objects
                search_result = data.get("_embedded", {}).get("searchResult", {})
                objects = search_result.get("_embedded", {}).get("objects", [])
                
                if not objects:
                    break
                    
                new_links = []
                for obj in objects:
                    # Formando a URL do front-end com base no UUID
                    item_data = obj.get("_embedded", {}).get("indexableObject", {})
                    uuid = item_data.get("uuid")
                    if uuid:
                        href = f"{self.base_domain}/items/{uuid}"
                        if href not in all_links:
                            new_links.append(href)
                
                if not new_links:
                    break
                    
                all_links.extend(new_links)
                # print(f"Página {page} completada, coletados {len(new_links)} links.")
                page += 1
                
            except Exception as e:
                print(f"Erro ao buscar na página {page} da API: {e}")
                break
                
        return list(set(all_links))

    def _extract_details(self, url: str) -> Optional[Dict[str, Any]]:
        # Podemos tentar o final /full, que geralmente disponibiliza o registro em HTML no DSpace 7
        full_meta_url = f"{url}/full"
        try:
            resp = requests.get(full_meta_url, timeout=30, verify=False)
            if resp.status_code == 404:
                resp = requests.get(url, timeout=30, verify=False)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
        except Exception as e:
            print(f"Erro acessando item {url}: {e}")
            return None

        dados = {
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

        # Extração através de meta tags (Padrão e SSR em DSpace 7)
        title_tag = soup.find("meta", attrs={"name": "citation_title"}) or soup.find("meta", attrs={"name": "DC.title"})
        if title_tag: dados["titulo"] = title_tag.get("content")

        author_tag = soup.find("meta", attrs={"name": "citation_author"}) or soup.find("meta", attrs={"name": "DC.creator"})
        if author_tag: dados["autor"] = self.normalize_author_name(author_tag.get("content"))

        date_tag = soup.find("meta", attrs={"name": "citation_date"}) or soup.find("meta", attrs={"name": "DC.date.issued"})
        if date_tag:
            match = re.search(r"\d{4}", date_tag.get("content"))
            if match:
                dados["ano"] = int(match.group(0))

        pdf_tag = soup.find("meta", attrs={"name": "citation_pdf_url"})
        if pdf_tag:
            raw_pdf = pdf_tag.get("content", "")
            # Substituir porta interna de preview (:4000) e sufixo (/download) pela URI de Stream direta
            if ":4000/bitstreams/" in raw_pdf and "/download" in raw_pdf:
                raw_pdf = raw_pdf.replace(":4000/bitstreams/", ":8443/server/api/core/bitstreams/")
                raw_pdf = raw_pdf.replace("/download", "/content")
            dados["link_pdf"] = raw_pdf

        abstract_tag = soup.find("meta", attrs={"name": "DCTERMS.abstract"}) or soup.find("meta", attrs={"name": "DC.description.abstract"})
        if abstract_tag:
            dados["resumo"] = abstract_tag.get("content")

        # Fallback de PDF se não estiver no meta tag
        if not dados["link_pdf"]:
            pdf_link = soup.find('a', href=lambda h: h and '/server/api/core/bitstreams/' in h and '/content' in h)
            if pdf_link:
                href = pdf_link.get("href", "")
                if not href.startswith("http"): href = f"{self.base_domain}{href}"
                dados["link_pdf"] = href

        # Extrair tabelas (DSpace Angular /full usa class="ds-field-row" dentro de "ds-item-page-fields" ou "tr" se table)
        rows = soup.find_all("tr")
        if not rows:
            # Estrutura do DSpace 7 metadata-field-wrapper
            rows = soup.find_all("div", class_="row")

        for row in rows:
            text = row.get_text(separator=" ", strip=True).lower()
            cell_vals = []
            
            # Se for tr/td
            if row.name == "tr":
                cols = row.find_all("td")
                if len(cols) >= 2:
                    label = cols[0].get_text(strip=True).lower()
                    val = cols[1].get_text(strip=True)
                    cell_vals = [(label, val)]
            else:
                # Se for classes do bs4
                labels = row.select(".item-page-field-label")
                vals = row.select(".item-page-field-value")
                if not labels or not vals:
                    # Em `/full` no DSpace 7, as trs/tds formam o <tbody>
                    # Se não for, as linhas <div class="row"> têm text/span
                    continue
                # Agrupando labels e values
                if len(labels) == 1 and len(vals) == 1:
                    cell_vals = [(labels[0].get_text(strip=True).lower(), vals[0].get_text(strip=True))]

            for label, val in cell_vals:
                if any(k in label for k in ["orientador", "advisor", "dc.contributor.advisor"]):
                    dados["orientador"] = self.normalize_author_name(val)
                elif any(k in label for k in ["assunto", "palavra-chave", "keyword", "subject", "dc.subject"]):
                    if dados["assuntos"]:
                        dados["assuntos"] += f"; {val}"
                    else:
                        dados["assuntos"] = val
                elif any(k in label for k in ["tipo", "type", "dc.type"]):
                    if not dados["tipo_documento"] or dados["tipo_documento"] == "Item":
                        dados["tipo_documento"] = val
                # Fallback
                elif not dados.get("resumo") and any(k in label for k in ["resumo", "abstract", "dc.description.abstract"]):
                    dados["resumo"] = val
                elif not dados.get("ano") and any(k in label for k in ["data", "date", "dc.date.issued"]):
                    match = re.search(r"\d{4}", val)
                    if match: dados["ano"] = int(match.group(0))

        if dados.get("assuntos"):
            dados["assuntos"] = self.normalize_keywords(dados["assuntos"])
            dados["palavras_chave"] = dados["assuntos"]

        if dados["tipo_documento"]:
            typ_lower = dados["tipo_documento"].lower()
            if "disserta" in typ_lower:
                dados["tipo_documento"] = "Dissertação"
            elif "tese" in typ_lower:
                dados["tipo_documento"] = "Tese"
        
        # O default para o Unijuí
        if not dados["tipo_documento"]:
            dados["tipo_documento"] = "Dissertação" # Assumindo default

        if dados["link_pdf"] and dados["titulo"]:
            dados["caminho_local"] = self.download_pdf(dados["link_pdf"], dados["titulo"])

        # Referencia
        if not dados["referencia"] and dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                parts = dados["autor"].split()
                dados["referencia"] = f"{parts[-1].upper()}, {' '.join(parts[:-1])}. {dados['titulo']} {dados['ano']}."
            except:
                pass

        return dados

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UNIJUÍ Scraper — Iniciando\n{'='*60}\n")
        all_links = self._get_item_links()
        existing_urls = existing_urls or set()
        
        ignored_urls = {
            "https://bibliodigital.unijui.edu.br/items/7b99dc7c-825d-471f-94ac-ddd9cb1733e2",
            "https://bibliodigital.unijui.edu.br/items/a3ae36cd-8eac-4e9a-9e74-b047e1faf194",
            "https://bibliodigital.unijui.edu.br/items/1132bcf0-16d2-4585-8350-1a6bd69e79bf"
        }

        print(f"Total links encontrados: {len(all_links)}. Verificando novos títulos...")
        results = []
        
        for link in tqdm(all_links, desc="Processando"):
            if link in ignored_urls:
                continue
                
            dados = self._extract_details(link)
            if dados and dados.get("titulo"):
                title_norm = dados["titulo"].strip().lower()
                if title_norm in existing_urls: 
                    continue
                results.append(dados)

                
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas para UNIJUÍ.")
        return results
