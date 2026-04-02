import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UfrnScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UFRN"
        self.ppg_name = "Programa de Pós-graduação em Estudos Urbanos e Regionais"
        self.institution_id = 18
        self.ppg_id = 18
        
        # Mapeamento de Collections do DSpace 7 para o Tipo de Documento
        self.collections = {
            "cd59c922-9ece-4007-a723-0a019d52a4ef": "Dissertação",
            "c3953a0e-15e2-4027-8cce-58a38b2be1df": "Tese"
        }
        
        # DSpace 7 Base Domain
        self.base_domain = "https://repositorio.ufrn.br"
        self.api_base = f"{self.base_domain}/server/api"
        
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    @staticmethod
    def _clean_filename(filename: str) -> str:
        return "".join(c for c in filename if c.isalnum() or c == " ").strip().replace(" ", "_")

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            filename = f"UFRN_{self._clean_filename(title)}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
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

    def _get_item_links(self, scope_id: str) -> List[str]:
        all_links = []
        page = 0
        
        # Discovery via REST API
        api_search_base = f"{self.api_base}/discover/search/objects?scope={scope_id}&size=100"
        
        while True:
            url = f"{api_search_base}&page={page}"
            try:
                resp = requests.get(url, timeout=30, verify=False)
                resp.raise_for_status()
                data = resp.json()
                
                search_result = data.get("_embedded", {}).get("searchResult", {})
                objects = search_result.get("_embedded", {}).get("objects", [])
                
                if not objects:
                    break
                    
                new_links = []
                for obj in objects:
                    item_data = obj.get("_embedded", {}).get("indexableObject", {})
                    uuid = item_data.get("uuid")
                    if uuid:
                        # Usamos a URL do frontend, mas o scraper vai converter para API
                        href = f"{self.base_domain}/items/{uuid}"
                        if href not in all_links:
                            new_links.append(href)
                
                if not new_links:
                    break
                    
                all_links.extend(new_links)
                
                page_info = search_result.get("page", {})
                if page + 1 >= page_info.get("totalPages", 1):
                    break
                page += 1
            except Exception as e:
                print(f"Erro ao buscar na página {page} da API (Scope {scope_id}): {e}")
                break
                
        return list(set(all_links))

    def _get_metadata_value(self, metadata: Dict, key: str) -> Optional[str]:
        values = metadata.get(key, [])
        if not values:
            return None
        return "; ".join([v.get("value", "") for v in values if v.get("value")])

    def _get_pdf_link(self, item_uuid: str) -> Optional[str]:
        bundles_url = f"{self.api_base}/core/items/{item_uuid}/bundles"
        try:
            resp = requests.get(bundles_url, timeout=20, verify=False)
            if resp.status_code == 200:
                bundles = resp.json().get("_embedded", {}).get("bundles", [])
                for bundle in bundles:
                    if bundle.get("name") == "ORIGINAL":
                        bitstreams_url = bundle.get("_links", {}).get("bitstreams", {}).get("href")
                        if bitstreams_url:
                            b_resp = requests.get(bitstreams_url, timeout=20, verify=False)
                            if b_resp.status_code == 200:
                                bitstreams = b_resp.json().get("_embedded", {}).get("bitstreams", [])
                                for b in bitstreams:
                                    if b.get("name", "").lower().endswith(".pdf"):
                                        return b.get("_links", {}).get("content", {}).get("href")
        except Exception as e:
            pass
        return None

    def _extract_details(self, url: str, tipo_padrao: str) -> Optional[Dict[str, Any]]:
        # Extrair UUID da URL
        match = re.search(r'items/([a-f0-9\-]+)', url)
        if not match:
            return None
        
        uuid = match.group(1)
        api_url = f"{self.api_base}/core/items/{uuid}"
        
        try:
            resp = requests.get(api_url, timeout=30, verify=False)
            resp.raise_for_status()
            item_json = resp.json()
        except Exception as e:
            print(f"Erro acessando API para item {uuid}: {e}")
            return None

        metadata = item_json.get("metadata", {})
        
        dados = {
            "tipo_documento": tipo_padrao, 
            "autor": self.normalize_author_name(self._get_metadata_value(metadata, "dc.contributor.author")), 
            "titulo": self._get_metadata_value(metadata, "dc.title"), 
            "orientador": self.normalize_author_name(self._get_metadata_value(metadata, "dc.contributor.advisor")),
            "coorientador": self.normalize_author_name(self._get_metadata_value(metadata, "dc.contributor.coadvisor")) or "N/A", 
            "assuntos": self.normalize_keywords(self._get_metadata_value(metadata, "dc.subject")), 
            "autores_secundarios": "",
            "link_pdf": self._get_pdf_link(uuid), 
            "palavras_chave": None, 
            "fonte_url": url, 
            "ano": None,
            "caminho_local": None, 
            "resumo": self._get_metadata_value(metadata, "dc.description.resumo") or self._get_metadata_value(metadata, "dc.description.abstract"), 
            "referencia": None,
        }

        # Extração do ano
        date_issued = self._get_metadata_value(metadata, "dc.date.issued")
        if date_issued:
            match_ano = re.search(r"\d{4}", date_issued)
            if match_ano:
                dados["ano"] = int(match_ano.group(0))

        if dados["assuntos"]:
            dados["palavras_chave"] = dados["assuntos"]

        if dados["link_pdf"] and dados["titulo"]:
            dados["caminho_local"] = self.download_pdf(dados["link_pdf"], dados["titulo"])

        # Referencia ABNT
        if not dados["referencia"] and dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                parts = dados["autor"].split()
                if len(parts) > 1:
                    dados["referencia"] = f"{parts[-1].upper()}, {' '.join(parts[:-1])}. {dados['titulo']}. {self.university_name}, {dados['ano']}."
                else:
                    dados["referencia"] = f"{dados['autor'].upper()}. {dados['titulo']}. {self.university_name}, {dados['ano']}."
            except:
                pass

        return dados

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UFRN Scraper (API mode) — Iniciando\n{'='*60}\n")
        existing_urls = existing_urls or set()
        results = []
        
        for scope_id, text_type in self.collections.items():
            print(f"Buscando links para coleção: {text_type} (Scope {scope_id})...")
            links = self._get_item_links(scope_id)
            print(f"Total de links encontrados para {text_type}: {len(links)}.")
            
            for link in tqdm(links, desc=f"Processando {text_type}"):
                dados = self._extract_details(link, tipo_padrao=text_type)
                
                if dados and dados.get("titulo"):
                    title_norm = dados["titulo"].strip().lower()
                    if title_norm in existing_urls: 
                        continue
                    results.append(dados)
                    
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas para UFRN.")
        return results
