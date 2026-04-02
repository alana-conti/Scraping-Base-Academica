import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class UnivapScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UNIVAP"
        self.ppg_name = "Programa de Pós-graduação em Planejamento Urbano e Regional"
        
        # Mapeamento de Collections do DSpace 7 para o Tipo de Documento
        self.collections = {
            "a6e3dc3f-7e5d-436c-885f-4ef9b3594a95": "Dissertação",
            "b3580c26-0586-4fbf-b52d-30c8a6fde82a": "Tese"
        }
        
        self.base_domain = "https://repositorio.univap.br"
        
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    @staticmethod
    def _clean_filename(filename: str) -> str:
        return "".join(c for c in filename if c.isalnum() or c == " ").strip().replace(" ", "_")

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            filename = f"UNIVAP_{self._clean_filename(title)}.pdf"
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

    def _get_item_links(self, scope_id: str) -> List[str]:
        all_links = []
        page = 0
        
        # Assim como a Unijuí, a Univap utiliza o DSpace 7. Buscamos usando a REST API para paginação:
        api_search_base = f"https://repositorio.univap.br/server/api/discover/search/objects?scope={scope_id}&size=20"
        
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
                page += 1
                
            except Exception as e:
                print(f"Erro ao buscar na página {page} da API (Scope {scope_id}): {e}")
                break
                
        return list(set(all_links))

    def _extract_details(self, url: str, tipo_padrao: str) -> Optional[Dict[str, Any]]:
        # Tentamos o final /full, que geralmente disponibiliza o registro completo em HTML no DSpace 7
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
            "tipo_documento": tipo_padrao, 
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
            # Substituir rota API ou porta interna de visualização
            if ":4000/bitstreams/" in raw_pdf and "/download" in raw_pdf:
                raw_pdf = raw_pdf.replace(":4000/bitstreams/", ":8443/server/api/core/bitstreams/")
                raw_pdf = raw_pdf.replace("/download", "/content")
            # Muitas vezes o DSpace 7 Angular SSR retorna links da API localmente (localhost:8080/server...). Se sim, arrumamos:
            if "localhost" in raw_pdf or "127.0.0.1" in raw_pdf:
                # Fallback: tentar extrair logo abaixo
                raw_pdf = ""
            if raw_pdf and not raw_pdf.startswith("http"):
                raw_pdf = f"{self.base_domain}{raw_pdf}"
            dados["link_pdf"] = raw_pdf

        abstract_tag = soup.find("meta", attrs={"name": "DCTERMS.abstract"}) or soup.find("meta", attrs={"name": "DC.description.abstract"})
        if abstract_tag:
            dados["resumo"] = abstract_tag.get("content")

        # Fallback de PDF se não estiver no meta tag ou contiver localhost
        if not dados.get("link_pdf"):
            # Procurar link para \/server\/api\/core\/bitstreams\/[UUID]\/content
            pdf_link = soup.find('a', href=lambda h: h and '/server/api/core/bitstreams/' in h and '/content' in h)
            if pdf_link:
                href = pdf_link.get("href", "")
                if not href.startswith("http"): href = f"{self.base_domain}{href}"
                dados["link_pdf"] = href

        # Extrair detalhes das tabelas na view /full do DSpace7
        rows = soup.find_all("tr")
        if not rows:
            # Estrutura do DSpace 7 metadata-field-wrapper
            rows = soup.find_all("div", class_="row")

        for row in rows:
            cell_vals = []
            if row.name == "tr":
                cols = row.find_all("td")
                if len(cols) >= 2:
                    label = cols[0].get_text(strip=True).lower()
                    val = cols[1].get_text(strip=True)
                    cell_vals = [(label, val)]
            else:
                labels = row.select(".item-page-field-label")
                vals = row.select(".item-page-field-value")
                if len(labels) == 1 and len(vals) == 1:
                    cell_vals = [(labels[0].get_text(strip=True).lower(), vals[0].get_text(strip=True))]

            for label, val in cell_vals:
                if any(k in label for k in ["orientador", "advisor", "dc.contributor.advisor"]):
                    dados["orientador"] = self.normalize_author_name(val)
                elif any(k in label for k in ["assunto", "palavra-chave", "keyword", "subject", "dc.subject"]):
                    if dados["assuntos"]:
                        if val not in dados["assuntos"]:
                            dados["assuntos"] += f"; {val}"
                    else:
                        dados["assuntos"] = val
                elif any(k in label for k in ["coorientador", "coadvisor", "dc.contributor.coadvisor"]):
                    if dados["coorientador"] == "N/A":
                        dados["coorientador"] = self.normalize_author_name(val)
                    else:
                        dados["coorientador"] += f"; {self.normalize_author_name(val)}"
                # Fallback
                elif not dados.get("autor") and any(k in label for k in ["autor", "author", "dc.contributor.author"]):
                    dados["autor"] = self.normalize_author_name(val)
                elif not dados.get("titulo") and any(k in label for k in ["título", "title", "dc.title"]):
                    dados["titulo"] = val
                elif not dados.get("resumo") and any(k in label for k in ["resumo", "abstract", "dc.description.abstract"]):
                    # Evitamos abstract2 se for inglês e buscamos priorizar o português
                    if "abstract2" not in label:
                        dados["resumo"] = val
                elif not dados.get("ano") and any(k in label for k in ["data", "date", "dc.date.issued"]):
                    match = re.search(r"\d{4}", val)
                    if match: dados["ano"] = int(match.group(0))

        if dados.get("assuntos"):
            dados["assuntos"] = self.normalize_keywords(dados["assuntos"])
            dados["palavras_chave"] = dados["assuntos"]
            
        # O default para este scraper segue o mapeamento baseado na url, mas podemos sobreescrever se explícito
        if dados.get("tipo_documento") == "Dissertação" and dados.get("tipo_documento_dspace") == "Tese":
             dados["tipo_documento"] = "Tese"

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
        print(f"\n{'='*60}\n  UNIVAP Scraper — Iniciando\n{'='*60}\n")
        existing_urls = existing_urls or set()
        
        results = []
        
        for scope_id, text_type in self.collections.items():
            print(f"Buscando links para coleção: {text_type} (Scope {scope_id})...")
            links = self._get_item_links(scope_id)
            print(f"Total de links encontrados para {text_type}: {len(links)}.")
            
            excluded_links = {
                "https://repositorio.univap.br/items/b8222124-6c80-4a15-a216-38ade18b3679",
                "https://repositorio.univap.br/items/e78d35f7-5134-4f45-865b-acf043d997a9",
                "https://repositorio.univap.br/items/d63fb82c-d813-4891-900f-a56745b83171"
            }
            
            for link in tqdm(links, desc=f"Processando {text_type}"):
                if link in excluded_links:
                    continue
                # Podemos verificar se o link já existe para economizar chamadas
                # Mas base.py manda urls com títulos na DB. Em scrpaers atuais a checagem é feita depois.
                dados = self._extract_details(link, tipo_padrao=text_type)
                
                if dados and dados.get("titulo"):
                    title_norm = dados["titulo"].strip().lower()
                    if title_norm in existing_urls: 
                        continue
                    results.append(dados)
                    
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas para UNIVAP.")
        return results
