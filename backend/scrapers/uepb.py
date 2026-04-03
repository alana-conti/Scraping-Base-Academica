import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UepbScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UEPB"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional"
        
        self.base_domain = "https://repositorio.uepb.edu.br"
        # UUID da comunidade obtido do HTML fornecido
        self.scope = "ac092317-5e3b-4abc-814b-1aca7bf08dc9"
        
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    @staticmethod
    def _clean_filename(filename: str) -> str:
        return "".join(c for c in filename if c.isalnum() or c == " ").strip().replace(" ", "_")

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            filename = f"UEPB_{self._clean_filename(title)}.pdf"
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

    def _get_item_links(self) -> List[str]:
        all_links = []
        page = 0
        
        # DSpace 7/9 API endpoint
        api_search_base = f"{self.base_domain}/server/api/discover/search/objects?scope={self.scope}&size=20"
        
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
                        href = f"{self.base_domain}/items/{uuid}/full"
                        if href not in all_links:
                            new_links.append(href)
                
                if not new_links:
                    break
                    
                all_links.extend(new_links)
                page += 1
                
            except Exception as e:
                print(f"Erro ao buscar na página {page} da API: {e}")
                break
                
        return list(set(all_links))

    def _extract_details(self, url: str) -> Optional[Dict[str, Any]]:
        try:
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

        # Extração via tabela de metadados completos (/full)
        metadata_table = soup.select_one("table.table-striped")
        if metadata_table:
            rows = metadata_table.find_all("tr")
            found_subjects = []
            advisors = []
            
            for row in rows:
                cols = row.find_all("td")
                if len(cols) < 2: continue
                
                label = cols[0].get_text(strip=True).lower()
                value = cols[1].get_text(strip=True)
                
                if not label or not value: continue
                
                if label == "dc.title" and not dados["titulo"]:
                    dados["titulo"] = value
                elif label == "dc.creator" or label == "dc.contributor.author":
                    if not dados["autor"]:
                        dados["autor"] = self.normalize_author_name(value)
                elif re.match(r"^dc\.contributor\.advisor\d*$", label):
                    advisors.append(self.normalize_author_name(value))
                elif label == "dc.date.issued":
                    match = re.search(r"\d{4}", value)
                    if match:
                        dados["ano"] = int(match.group(0))
                elif label == "dc.description.resumo":
                    dados["resumo"] = value  # Preferência por resumo em português
                elif label == "dc.description.abstract" and not dados["resumo"]:
                    dados["resumo"] = value
                elif label == "dc.subject":
                    found_subjects.append(value)
                elif label == "dc.type":
                    dados["tipo_documento"] = value

            if advisors:
                dados["orientador"] = "; ".join(advisors)
            
            if found_subjects:
                dados["assuntos"] = self.normalize_keywords("; ".join(found_subjects))
                dados["palavras_chave"] = dados["assuntos"]

        # Correção do Link do PDF e Normalização de Domínio
        pdf_tag = soup.find("meta", attrs={"name": "citation_pdf_url"})
        if pdf_tag:
            href = pdf_tag.get("content")
            # Substituir IP interno pelo domínio público
            href = href.replace("http://200.129.73.159:4000", self.base_domain)
            dados["link_pdf"] = href

        if not dados["link_pdf"]:
            # Fallback buscando pelo link de download na tabela ou seção de arquivos
            pdf_link = soup.find('a', href=lambda h: h and '/bitstreams/' in h and '/download' in h)
            if pdf_link:
                href = pdf_link.get("href", "")
                if not href.startswith("http"):
                    href = f"{self.base_domain}{href}"
                else:
                    href = href.replace("http://200.129.73.159:4000", self.base_domain)
                dados["link_pdf"] = href

        # Normalização do Tipo de Documento
        if dados["tipo_documento"]:
            typ_lower = dados["tipo_documento"].lower()
            if "disserta" in typ_lower:
                dados["tipo_documento"] = "Dissertação"
            elif "tese" in typ_lower:
                dados["tipo_documento"] = "Tese"
        else:
            dados["tipo_documento"] = "Dissertação"

        # Download do PDF
        if dados["link_pdf"] and dados["titulo"]:
            dados["caminho_local"] = self.download_pdf(dados["link_pdf"], dados["titulo"])

        # Referência ABNT simplificada
        if not dados["referencia"] and dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                author_parts = dados["autor"].split(";")[0] # Pega o primeiro autor se houver múltiplos
                parts = author_parts.split()
                if len(parts) > 1:
                    dados["referencia"] = f"{parts[-1].upper()}, {' '.join(parts[:-1])}. {dados['titulo']} {dados['ano']}."
                else:
                    dados["referencia"] = f"{author_parts.upper()}. {dados['titulo']} {dados['ano']}."
            except:
                pass

        return dados

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UEPB Scraper — Iniciando\n{'='*60}\n")
        all_links = self._get_item_links()
        existing_urls = existing_urls or set()
        
        print(f"Total links encontrados: {len(all_links)}. Verificando novos itens...")
        results = []
        
        for link in tqdm(all_links, desc="Processando"):
            dados = self._extract_details(link)
            if dados and dados.get("titulo"):
                title_norm = dados["titulo"].strip().lower()
                if title_norm in existing_urls: 
                    continue
                results.append(dados)
                
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas para UEPB.")
        return results
