import os
import re
import requests
import urllib3
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class UnifesspaScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UNIFESSPA"
        self.ppg_name = "Programa de Pós-graduação em Planejamento e Desenvolvimento Regional e Urbano na Amazônia"
        self.university_id = 25
        self.ppg_id = 27
        
        # Repositório DSpace 7
        self.base_domain = "https://ri.unifesspa.edu.br"
        self.collection_uuid = "1b36821f-f161-4494-a4b9-815b4d811101"
        self.api_base = f"{self.base_domain}/server/api"
        
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*"
        }
        
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    @staticmethod
    def _clean_filename(filename: str) -> str:
        return "".join(c for c in filename if c.isalnum() or c == " ").strip().replace(" ", "_")

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            filename = f"UNIFESSPA_{self._clean_filename(title)[:100]}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
            if os.path.exists(filepath):
                return filepath
                
            response = requests.get(url, stream=True, verify=False, timeout=60, headers=self.headers)
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk: f.write(chunk)
                return filepath
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
        return None

    def _get_metadata_value(self, metadata: Dict[str, List[Dict[str, Any]]], key: str) -> Optional[str]:
        """Auxiliar para extrair valores da estrutura de metadados do DSpace 7."""
        values = metadata.get(key, [])
        if values:
            return values[0].get("value")
        return None

    def _fetch_pdf_from_api(self, item_uuid: str) -> Optional[str]:
        """Busca o link do PDF original via API de bundles do DSpace 7."""
        try:
            bundles_url = f"{self.api_base}/core/items/{item_uuid}/bundles"
            resp = requests.get(bundles_url, headers=self.headers, verify=False, timeout=20)
            resp.raise_for_status()
            data = resp.json()
            
            bundles = data.get("_embedded", {}).get("bundles", [])
            for bundle in bundles:
                if bundle.get("name") == "ORIGINAL":
                    bitstreams_url = bundle.get("_links", {}).get("bitstreams", {}).get("href")
                    if bitstreams_url:
                        b_resp = requests.get(bitstreams_url, headers=self.headers, verify=False, timeout=20)
                        b_data = b_resp.json()
                        bitstreams = b_data.get("_embedded", {}).get("bitstreams", [])
                        if bitstreams:
                            # Pega o primeiro bitstream que termina em .pdf
                            for b in bitstreams:
                                if b.get("name", "").lower().endswith(".pdf"):
                                    return b.get("_links", {}).get("content", {}).get("href")
                            # Fallback para o primeiro
                            return bitstreams[0].get("_links", {}).get("content", {}).get("href")
        except Exception as e:
            print(f"Erro ao buscar PDF na API para {item_uuid}: {e}")
        return None

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UNIFESSPA Scraper (API-Based) — Iniciando\n{'='*60}\n")
        existing_urls = existing_urls or set()
        results = []
        page = 0
        
        api_search_url = f"{self.api_base}/discover/search/objects?scope={self.collection_uuid}&size=20"
        
        print(f"Consultando API da UNIFESSPA...")
        
        while True:
            url = f"{api_search_url}&page={page}"
            try:
                resp = requests.get(url, headers=self.headers, timeout=30, verify=False)
                resp.raise_for_status()
                data = resp.json()
                
                search_result = data.get("_embedded", {}).get("searchResult", {})
                objects = search_result.get("_embedded", {}).get("objects", [])
                
                if not objects:
                    break
                
                print(f"Processando página {page} da API ({len(objects)} itens)...")
                
                for obj in objects:
                    item_data = obj.get("_embedded", {}).get("indexableObject", {})
                    uuid = item_data.get("uuid")
                    metadata = item_data.get("metadata", {})
                    
                    if not uuid: continue
                    
                    title = self._get_metadata_value(metadata, "dc.title")
                    if not title: continue
                    
                    # Verificação de duplicados por título (conforme padrão do main.py)
                    title_norm = title.strip().lower()
                    if title_norm in existing_urls:
                        continue
                    
                    # Extração de campos via API Metadata
                    author = self._get_metadata_value(metadata, "dc.contributor.author") or self._get_metadata_value(metadata, "dc.creator")
                    date = self._get_metadata_value(metadata, "dc.date.issued")
                    abstract = self._get_metadata_value(metadata, "dc.description.abstract")
                    advisor = self._get_metadata_value(metadata, "dc.contributor.advisor1") or self._get_metadata_value(metadata, "dc.contributor.advisor")
                    doc_type = self._get_metadata_value(metadata, "dc.type")
                    
                    # Assuntos/Keywrods (Múltiplos valores)
                    subjects = metadata.get("dc.subject", [])
                    keywords = "; ".join([s.get("value") for s in subjects if s.get("value")])
                    
                    ano = None
                    if date:
                        match = re.search(r"\d{4}", date)
                        if match: ano = int(match.group(0))
                    
                    item_url = f"{self.base_domain}/items/{uuid}"
                    
                    dados = {
                        "tipo_documento": doc_type, 
                        "autor": self.normalize_author_name(author) if author else "Desconhecido", 
                        "titulo": title, 
                        "orientador": self.normalize_author_name(advisor) if advisor else "Não informado",
                        "coorientador": "N/A", 
                        "assuntos": self.normalize_keywords(keywords), 
                        "autores_secundarios": "",
                        "link_pdf": None, 
                        "palavras_chave": self.normalize_keywords(keywords), 
                        "fonte_url": item_url, 
                        "ano": ano,
                        "caminho_local": None, 
                        "resumo": abstract, 
                        "referencia": None
                    }

                    # Normalização de Tipo
                    if dados["tipo_documento"]:
                        t = dados["tipo_documento"].lower()
                        if "disserta" in t: dados["tipo_documento"] = "Dissertação"
                        elif "tese" in t: dados["tipo_documento"] = "Tese"
                    if not dados["tipo_documento"]: dados["tipo_documento"] = "Dissertação"

                    # Busca o PDF via API de bundles
                    pdf_url = self._fetch_pdf_from_api(uuid)
                    if pdf_url:
                        dados["link_pdf"] = pdf_url
                        dados["caminho_local"] = self.download_pdf(pdf_url, title)

                    # Referência ABNT básica
                    if dados["autor"] and dados["titulo"] and dados["ano"]:
                        try:
                            parts = dados["autor"].split()
                            if len(parts) > 1:
                                dados["referencia"] = f"{parts[-1].upper()}, {' '.join(parts[:-1])}. {dados['titulo']}. {dados['ano']}."
                        except: pass

                    results.append(dados)
                
                page += 1
                
            except Exception as e:
                print(f"Erro na extração (página {page}): {e}")
                break
                
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas para UNIFESSPA.")
        return results
