import os
import re
import requests
import urllib3
from typing import List, Dict, Any, Optional
from tqdm import tqdm
from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UnifacsScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UNIFACS"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional e Urbano"
        self.base_url = "https://repositorio.animaeducacao.com.br"
        self.api_base_url = "https://repositorio-api.animaeducacao.com.br/server/api"
        self.collection_uuid = "5f1f3f75-daf5-4e93-95b3-d21a0472a677"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir): os.makedirs(self.download_dir)

    @staticmethod
    def _clean_filename(filename: str) -> str:
        cleaned = "".join(c for c in filename if c.isalnum() or c == " ").strip().replace(" ", "_")
        return cleaned[:150]

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            filename = f"{self._clean_filename(title)}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            if os.path.exists(filepath): return filepath
            response = requests.get(url, stream=True, verify=False, timeout=60)
            if response.status_code == 200:
                with open(filepath, "wb") as f: f.write(response.content)
                return filepath
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
        return None

    def _get_item_links(self) -> List[str]:
        links = []
        page, size = 0, 20
        while True:
            search_url = f"{self.api_base_url}/discover/search/objects"
            params = {"scope": self.collection_uuid, "dsoType": "item", "page": page, "size": size}
            try:
                resp = requests.get(search_url, params=params, verify=False, timeout=30)
                data = resp.json()
                results = data.get("_embedded", {}).get("searchResult", {}).get("_embedded", {}).get("objects", [])
                if not results: break
                for obj in results:
                    uuid = obj.get("_embedded", {}).get("indexableObject", {}).get("id")
                    if uuid: links.append(uuid)
                total_pages = data.get("_embedded", {}).get("searchResult", {}).get("page", {}).get("totalPages", 1)
                page += 1
                if page >= total_pages: break
            except: break
        return links

    def _extract_details(self, uuid: str) -> Optional[Dict[str, Any]]:
        item_url = f"{self.api_base_url}/core/items/{uuid}"
        try:
            resp = requests.get(item_url, verify=False, timeout=30)
            item_data = resp.json()
        except: return None

        metadata = item_data.get("metadata", {})
        def get_meta(key):
            values = metadata.get(key, [])
            return values[0].get("value") if values else None

        handle = item_data.get("handle")
        dados = {
            "tipo_documento": get_meta("dc.type") or "Dissertação",
            "autor": get_meta("dc.contributor.author"),
            "titulo": get_meta("dc.title"),
            "orientador": get_meta("dc.contributor.advisor") or "N/A",
            "coorientador": "N/A",
            "assuntos": ", ".join([m.get("value") for m in metadata.get("dc.subject", [])]),
            "autores_secundarios": "", "link_pdf": None, "palavras_chave": None,
            "fonte_url": f"{self.base_url}/handle/{handle}" if handle else f"{self.base_url}/items/{uuid}",
            "ano": None, "caminho_local": None, "resumo": get_meta("dc.description.abstract"), "referencia": None,
        }
        dados["palavras_chave"] = dados["assuntos"]

        date_str = get_meta("dc.date.issued")
        if date_str:
            match = re.search(r"\d{4}", date_str)
            if match: dados["ano"] = int(match.group(0))

        bundles_url = item_data.get("_links", {}).get("bundles", {}).get("href")
        if bundles_url:
            try:
                b_resp = requests.get(bundles_url, verify=False, timeout=30)
                bundles = b_resp.json().get("_embedded", {}).get("bundles", [])
                orig = next((b for b in bundles if b.get("name") == "ORIGINAL"), None)
                if orig:
                    bs_url = orig.get("_links", {}).get("bitstreams", {}).get("href")
                    bs_resp = requests.get(bs_url, verify=False, timeout=30)
                    bitstreams = bs_resp.json().get("_embedded", {}).get("bitstreams", [])
                    pdf_bs = next((b for b in bitstreams if b.get("name", "").lower().endswith(".pdf")), bitstreams[0] if bitstreams else None)
                    if pdf_bs: dados["link_pdf"] = pdf_bs.get("_links", {}).get("content", {}).get("href")
            except: pass

        if dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                parts = dados["autor"].split(',')
                if len(parts) >= 2: dados["autor"] = f"{parts[1].strip()} {parts[0].strip()}"
                p = dados["autor"].split()
                dados["referencia"] = f"{p[-1].upper()}, {' '.join(p[:-1])}. {dados['titulo']} {dados['ano']}."
            except: pass

        if dados["link_pdf"] and dados["titulo"]:
            dados["caminho_local"] = self.download_pdf(dados["link_pdf"], dados["titulo"])

        return dados

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UNIFACS Scraper (REST API) — Iniciando\n{'='*60}\n")
        all_uuids = self._get_item_links()
        existing_urls = existing_urls or set()
        EXCLUDED = ["f5d67433-11a1-4281-b016-f4ae28d39081", "821430c2-c1b4-4e5a-8a21-5c80cb3745d0"]
        results = []
        for uuid in tqdm(all_uuids, desc="Processando"):
            if uuid in EXCLUDED: continue
            dados = self._extract_details(uuid)
            if dados and dados.get('titulo'):
                title_norm = dados['titulo'].strip().lower()
                if title_norm in existing_urls: continue
                results.append(dados)
        return results
