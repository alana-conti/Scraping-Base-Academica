import os
import re
import requests
import urllib3
import pdfplumber
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UcamScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UCAM"
        self.ppg_name = "Programa de Pós-graduação em Planejamento Regional e Gestão da Cidade"
        
        self.base_urls = {
            "Dissertação": "https://cidades.ucam-campos.br/producoes/dissertacoes/",
            "Tese": "https://cidades.ucam-campos.br/producoes/teses/"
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
            clean_title = self._clean_filename(title)
            filename = f"UCAM_{clean_title[:80]}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
            if os.path.exists(filepath):
                return filepath
                
            headers = {"User-Agent": "Mozilla/5.0"}
            response = requests.get(url, stream=True, verify=False, timeout=60, headers=headers)
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk: f.write(chunk)
                return filepath
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
        return None

    def extract_from_pdf(self, pdf_path):
        if not pdf_path or not os.path.exists(pdf_path):
            return None, None
            
        try:
            text = ""
            with pdfplumber.open(pdf_path) as pdf:
                start_page = 0
                end_page = min(len(pdf.pages), 10)
                for i in range(start_page, end_page):
                    text += pdf.pages[i].extract_text() or ""
            
            if not text:
                return None, None

            resumo = None
            palavras_chave = None

            resumo_match = re.search(r"RESUMO\s*(.*?)\s*Palavras[- ]Chave", text, re.IGNORECASE | re.DOTALL)
            if resumo_match:
                resumo = resumo_match.group(1).strip()
                if 'RESUMO' in resumo.upper():
                    resumo = re.split(r'RESUMO', resumo, flags=re.IGNORECASE)[-1].strip()
                resumo = re.sub(r'^[\.\s]+', '', resumo)
            
            kw_match = re.search(r"Palavras[- ]Chave[:s]*\s*([^.]*)", text, re.IGNORECASE | re.DOTALL)
            if kw_match:
                palavras_chave = kw_match.group(1).strip()

            return resumo, palavras_chave

        except Exception as e:
            print(f"Erro ao extrair dados do PDF {pdf_path}: {e}")
            return None, None

    def _get_year_pages(self, base_url: str) -> List[str]:
        # Tenta buscar nas paginacoes
        pages_to_visit = [base_url]
        visited = set()
        year_links = set()
        
        headers = {"User-Agent": "Mozilla/5.0"}
        
        while pages_to_visit:
            url = pages_to_visit.pop(0)
            if url in visited:
                continue
            visited.add(url)
            
            try:
                resp = requests.get(url, verify=False, timeout=30, headers=headers)
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, "html.parser")
                
                # Procura por links de paginacao
                nav = soup.find("div", class_="navigation")
                if nav:
                    for a in nav.find_all("a", href=True):
                        link = a["href"]
                        if link not in visited and "page/" in link and link not in pages_to_visit:
                            pages_to_visit.append(link)
                
                # Procura links para paginas de anos usando o container exato do tema WP
                for a_title in soup.select(".post-title a"):
                    if a_title.has_attr("href"):
                        href = a_title["href"]
                        if "page/" not in href:
                            year_links.add(href)
                        
            except Exception as e:
                print(f"Erro ao buscar links em {url}: {e}")
                
        return list(year_links)

    def _extract_from_year_page(self, year_url: str, doc_type: str) -> List[Dict[str, Any]]:
        results = []
        headers = {"User-Agent": "Mozilla/5.0"}
        
        try:
            resp = requests.get(year_url, verify=False, timeout=30, headers=headers)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            
            content = soup.find("div", class_="entry-content") or soup.find("section", class_="box") or soup.body
            
            if not content:
                return results

            # Lermos o documento visualmente e particionamos em blocos delimitados pelo 'quadrado' ou inicio de item
            all_lines = []
            
            for child in content.descendants:
                name = getattr(child, "name", None)
                
                # Boundaries visuais: img (quadrado colorido front-titulo) ou <li> tag
                if name in ["img", "li"]:
                    all_lines.append("__NEW_ITEM_BOUND__")
                    
                # Link de PDF
                elif name == "a" and child.has_attr("href"):
                    href = child["href"]
                    # Verifica se e' PDF ou se o texto visual do proprio link indica download
                    is_download = ".pdf" in href.lower() or "download" in child.get_text().lower()
                    if is_download:
                        all_lines.append(f"__PDF_LINK__{href}")
                
                # Textos
                elif type(child).__name__ in ["NavigableString", "Text"]:
                    val = str(child).strip()
                    if val and val.lower() != "download":
                        # Em alguns logs textuais diretos com bullet
                        if val.startswith("◾") or val.startswith("■") or val.startswith("▪") or val.startswith("- "):
                            all_lines.append("__NEW_ITEM_BOUND__")
                            val = val[1:].strip()
                            if val.startswith(" "): val = val.strip()
                        
                        # Quebra linhas internas
                        for chunk in val.split("\n"):
                            chunk_clean = re.sub(r'^[\*\-\–]+\s*', '', chunk).strip()
                            chunk_clean = re.sub(r'^:+$', '', chunk_clean).strip()
                            if chunk_clean and len(chunk_clean) > 1:
                                all_lines.append(chunk_clean)
            
            # Divide raw lines em blocos por __NEW_ITEM_BOUND__
            blocks = []
            current = []
            for line in all_lines:
                if line == "__NEW_ITEM_BOUND__":
                    if current:
                        blocks.append(current)
                        current = []
                else:
                    current.append(line)
            if current:
                blocks.append(current)
                
            # Processa cada bloco 
            for lines in blocks:
                link_pdf = None
                
                # Extrai PDF
                clean_lines = []
                for L in lines:
                    if L.startswith("__PDF_LINK__"):
                        link_pdf = L.replace("__PDF_LINK__", "")
                    else:
                        clean_lines.append(L)
                        
                lines = clean_lines
                if len(lines) < 2:
                    continue # Nao parece com publicacao completa
                    
                # A ordem linear é: titulo, autor, e depois (banca, orientador, date, etc)
                titulo_raw = lines[0]
                autor_raw = lines[1] if len(lines) >= 2 else ""
                
                # Evitar que capture "Banca Examinadora:" como autor se autor sumiu
                if "banca" in autor_raw.lower() or "orientador" in autor_raw.lower():
                    autor_raw = ""
                
                titulo_raw = re.sub(r'^[\:\-\–\*\s]+', '', titulo_raw)
                autor_raw = re.sub(r'^[\:\-\–\*\s]+', '', autor_raw)

                orientador = ""
                data_defesa = ""
                ano = None
                
                for line in lines:
                    line_lower = line.lower()
                    if "orientador" in line_lower or "orientadora" in line_lower:
                        raw_or = line
                        raw_or = re.sub(r'(?i)\s*[\-\–]?\s*UCAM.*', '', raw_or)
                        raw_or = re.sub(r'(?i)\(orientadora?\)', '', raw_or)
                        orientador = self.normalize_author_name(raw_or.strip())
                    if "data de defesa" in line_lower:
                        match = re.search(r"(\d{2}/\d{2}/\d{4})", line)
                        if match:
                            data_defesa = match.group(1)
                            ano = int(data_defesa.split('/')[-1])
                
                # Fallback: tentar achar ano na URL da subpagina
                if not ano:
                    match_ano = re.search(r"-(\d{4})", year_url)
                    if match_ano:
                        ano = int(match_ano.group(1))

                dados = {
                    "tipo_documento": doc_type,
                    "autor": self.normalize_author_name(autor_raw),
                    "titulo": titulo_raw,
                    "orientador": orientador,
                    "coorientador": "N/A",
                    "assuntos": None,
                    "autores_secundarios": "",
                    "link_pdf": link_pdf,
                    "palavras_chave": None,
                    "fonte_url": year_url,
                    "ano": ano,
                    "caminho_local": None,
                    "resumo": None,
                    "referencia": None,
                }
                
                if dados["link_pdf"] and dados["titulo"]:
                    local_path = self.download_pdf(dados["link_pdf"], dados["titulo"])
                    dados["caminho_local"] = local_path
                    if local_path:
                        resumo, kws = self.extract_from_pdf(local_path)
                        dados["resumo"] = resumo
                        if kws:
                            dados["palavras_chave"] = self.normalize_keywords(kws)
                            dados["assuntos"] = dados["palavras_chave"]
                    
                if not dados["referencia"] and dados["autor"] and dados["titulo"] and dados["ano"]:
                    try:
                        parts = dados["autor"].split()
                        dados["referencia"] = f"{parts[-1].upper()}, {' '.join(parts[:-1])}. {dados['titulo']} {dados['ano']}."
                    except:
                        pass
                
                results.append(dados)
                
        except Exception as e:
            print(f"Erro ao extrair informacoes da subpagina {year_url}: {e}")
            
        return results

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UCAM Scraper — Iniciando\n{'='*60}\n")
        existing_urls = existing_urls or set()
        results = []
        
        for doc_type, base_url in self.base_urls.items():
            print(f"Buscando links de agrupamento por ano para: {doc_type}...")
            year_pages = self._get_year_pages(base_url)
            print(f"Encontradas {len(year_pages)} paginas de anos para {doc_type}.")
            
            # Print explicit list
            for yurl in list(year_pages):
                print(f" -> Mapeado: {yurl}")
                
            print(f"\nAcessando os {len(year_pages)} sites e contando publicações de {doc_type}:\n")
            
            for year_url in tqdm(year_pages, desc=f"Processando anos {doc_type}"):
                sub_results = self._extract_from_year_page(year_url, doc_type)
                print(f" [{doc_type}] Coletados {len(sub_results)} trabalhos na URL: {year_url}")
                
                # Filtra existentes e adiciona titulo padrao/verificao
                for dados in sub_results:
                    title_norm = dados["titulo"].strip().lower() if dados.get("titulo") else None
                    if title_norm and title_norm not in existing_urls:
                        # Assegurar que source seja unico ja que a mesma fonte tem varios itens
                        dados["fonte_url"] = f"{year_url}#{self._clean_filename(title_norm)}"
                        results.append(dados)
        
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas para UCAM.")
        return results
