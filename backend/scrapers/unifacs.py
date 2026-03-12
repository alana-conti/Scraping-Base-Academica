import os
import re
import requests
import urllib3
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

# Suppress SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UnifacsScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UNIFACS"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional e Urbano"
        self.base_url = "https://repositorio.animaeducacao.com.br"
        # DSpace 7+ REST API Base
        self.api_base_url = "https://repositorio-api.animaeducacao.com.br/server/api"
        # Collection UUID for handle ANIMA/32581
        self.collection_uuid = "5f1f3f75-daf5-4e93-95b3-d21a0472a677"
        
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    # ------------------------------------------------------------------ #
    #  Utilities                                                          #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _clean_filename(filename: str) -> str:
        """Remove special characters and truncate for Windows path limits."""
        cleaned = "".join(
            c for c in filename if c.isalnum() or c == " "
        ).strip().replace(" ", "_")
        return cleaned[:150]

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

    def _get_item_links(self) -> List[str]:
        """
        Fetch all item UUIDs from the collection using the Discovery REST API.
        """
        links: List[str] = []
        page = 0
        size = 20
        
        while True:
            search_url = f"{self.api_base_url}/discover/search/objects"
            params = {
                "scope": self.collection_uuid,
                "dsoType": "item",
                "page": page,
                "size": size
            }
            
            print(f"Buscando itens na API - Página {page}...")
            try:
                resp = requests.get(search_url, params=params, verify=False, timeout=30)
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                print(f"Erro ao acessar API de busca: {e}")
                break

            results = data.get("_embedded", {}).get("searchResult", {}).get("_embedded", {}).get("objects", [])
            if not results:
                break
            
            for obj in results:
                item = obj.get("_embedded", {}).get("indexableObject", {})
                uuid = item.get("id") or item.get("uuid")
                if uuid:
                    # We store the UUID to fetch details later
                    links.append(uuid)
            
            # Check for next page
            total_pages = data.get("_embedded", {}).get("searchResult", {}).get("page", {}).get("totalPages", 1)
            page += 1
            if page >= total_pages:
                break

        print(f"  → {len(links)} itens encontrados na coleção.")
        return links

    # ------------------------------------------------------------------ #
    #  Detail extraction                                                  #
    # ------------------------------------------------------------------ #

    def _extract_details(self, uuid: str) -> Optional[Dict[str, Any]]:
        """
        Fetch item metadata and bitstreams (PDF) using the REST API.
        """
        item_url = f"{self.api_base_url}/core/items/{uuid}"
        try:
            resp = requests.get(item_url, verify=False, timeout=30)
            resp.raise_for_status()
            item_data = resp.json()
        except Exception as e:
            print(f"Erro ao acessar detalhes do item {uuid}: {e}")
            return None

        metadata = item_data.get("metadata", {})
        
        def get_meta_value(key: str) -> Optional[str]:
            values = metadata.get(key, [])
            if values:
                return values[0].get("value")
            return None

        # --- Basic Metadata ---
        handle = item_data.get("handle")
        dados: Dict[str, Any] = {
            "tipo_documento": get_meta_value("dc.type") or "Dissertação",
            "autor": self.normalize_author_name(get_meta_value("dc.contributor.author") or ""),
            "titulo": get_meta_value("dc.title"),
            "orientador": self.normalize_author_name(get_meta_value("dc.contributor.advisor") or "N/A"),
            "coorientador": "N/A",
            "assuntos": self.normalize_keywords(", ".join([m.get("value") for m in metadata.get("dc.subject", [])])),
            "autores_secundarios": "",
            "link_pdf": None,
            "palavras_chave": self.normalize_keywords(", ".join([m.get("value") for m in metadata.get("dc.subject", [])])),
            "fonte_url": f"{self.base_url}/handle/{handle}" if handle else f"{self.base_url}/items/{uuid}",
            "ano": None,
            "caminho_local": None,
            "resumo": get_meta_value("dc.description.abstract"),
            "referencia": None,
        }

        # Date to Year
        date_str = get_meta_value("dc.date.issued")
        if date_str:
            year_match = re.search(r"\d{4}", date_str)
            if year_match:
                dados["ano"] = int(year_match.group(0))

        # --- PDF link (Bitstreams) ---
        # Look for the ORIGINAL bundle to find the PDF bitstream
        bundles_url = item_data.get("_links", {}).get("bundles", {}).get("href")
        if bundles_url:
            try:
                b_resp = requests.get(bundles_url, verify=False, timeout=30)
                if b_resp.status_code == 200:
                    bundles = b_resp.json().get("_embedded", {}).get("bundles", [])
                    original_bundle = next((b for b in bundles if b.get("name") == "ORIGINAL"), None)
                    if original_bundle:
                        bs_url = original_bundle.get("_links", {}).get("bitstreams", {}).get("href")
                        if bs_url:
                            bs_resp = requests.get(bs_url, verify=False, timeout=30)
                            if bs_resp.status_code == 200:
                                bitstreams = bs_resp.json().get("_embedded", {}).get("bitstreams", [])
                                # Prefer .pdf files
                                pdf_bs = next((b for b in bitstreams if b.get("name", "").lower().endswith(".pdf")), None)
                                if not pdf_bs and bitstreams:
                                    pdf_bs = bitstreams[0]
                                
                                if pdf_bs:
                                    # The download link is in _links.content.href
                                    dados["link_pdf"] = pdf_bs.get("_links", {}).get("content", {}).get("href")
            except Exception as e:
                print(f"Erro ao buscar PDF para {uuid}: {e}")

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

        # --- Download PDF ---
        if dados["link_pdf"] and dados["titulo"]:
            print(f"Baixando PDF: {dados['titulo']}")
            dados["caminho_local"] = self.download_pdf(dados["link_pdf"], dados["titulo"])

        return dados

    # ------------------------------------------------------------------ #
    #  Main entry point                                                   #
    # ------------------------------------------------------------------ #

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}")
        print(f"  UNIFACS Scraper (REST API) — Iniciando")
        print(f"{'='*60}\n")

        all_uuids = self._get_item_links()
        
        # URL restriction as requested by user
        EXCLUDED_URLS = [
            "https://repositorio.animaeducacao.com.br/items/f5d67433-11a1-4281-b016-f4ae28d39081"
            "https://repositorio.animaeducacao.com.br/items/821430c2-c1b4-4e5a-8a21-5c80cb3745d0"
            "https://repositorio.animaeducacao.com.br/items/2496a5b0-652b-4289-9faf-2b42b3877d82"
            "https://repositorio.animaeducacao.com.br/items/98c0a45d-e75a-419e-9073-19ad71527aa4"
            "https://repositorio.animaeducacao.com.br/items/b43ec8c9-d093-42ec-8a5e-8d2a92f6f558"
            "https://repositorio.animaeducacao.com.br/items/bd3aded0-105a-43f7-be79-71dde240db66"
        ]
        
        # Note: existing_urls contains handle/items URLs, not UUIDs.
        existing_urls = existing_urls or set()
        
        results: List[Dict[str, Any]] = []
        for uuid in tqdm(all_uuids, desc="Processando itens"):
            # Construct possible URLs for this UUID to check against exclusions
            # (In DSpace, an item can be accessed via /items/{uuid} or /handle/{handle})
            # We check both the UUID and the full excluded URL list.
            if any(uuid in excluded for excluded in EXCLUDED_URLS):
                continue

            dados = self._extract_details(uuid)
            if dados:
                if dados["fonte_url"] in existing_urls or dados["fonte_url"] in EXCLUDED_URLS:
                    continue
                results.append(dados)

        print(f"\nScraping concluído. {len(results)} novas publicações extraídas.")
        return results
