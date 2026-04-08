import os
import re
import requests
import urllib3
import pdfplumber
import io
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UemgScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UEMG"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional e Meio Ambiente"
        self.institution_id = 22
        self.ppg_id = 23
        
        self.base_url = "https://pos.uemg.br/producao/dissertacoes"
        self.domain = "https://pos.uemg.br"
        
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs", "uemg")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    def _clean_filename(self, filename: str) -> str:
        return "".join(c for c in filename if c.isalnum() or c == " ").strip().replace(" ", "_")

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            filename = f"UEMG_{self._clean_filename(title)[:100]}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
            if os.path.exists(filepath):
                return filepath
                
            response = requests.get(url, stream=True, verify=False, timeout=60, headers={'User-Agent': 'Mozilla/5.0'})
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk: f.write(chunk)
                return filepath
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
        return None

    def _get_category_links(self) -> List[str]:
        """Busca os links de todas as categorias (anos) disponiveis."""
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        try:
            resp = requests.get(self.base_url, timeout=30, verify=False, headers=headers)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # No PhocaDownload, categorias costumam estar em links que contêm 'category'
            categories = []
            # Procurar por links no corpo principal que levam a categorias
            links = soup.find_all("a", href=re.compile(r"/category/\d+"))
            for a in links:
                href = a.get("href")
                if not href.startswith("http"):
                    href = self.domain + href
                if href not in categories:
                    categories.append(href)
            
            return categories
        except Exception as e:
            print(f"Erro ao buscar categorias: {e}")
            return [f"{self.base_url}/category/303-2024"] # Fallback para a URL inicial

    def _extract_from_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """Extrai resumo, palavras-chave e orientador das 10 primeiras paginas do PDF."""
        data = {
            "resumo": None,
            "palavras_chave": None,
            "orientador": None
        }
        
        if not pdf_path or not os.path.exists(pdf_path):
            return data
            
        try:
            text = ""
            with pdfplumber.open(pdf_path) as pdf:
                # Extrair das 10 primeiras paginas
                num_pages = min(len(pdf.pages), 10)
                for i in range(num_pages):
                    page_text = pdf.pages[i].extract_text()
                    if page_text:
                        text += page_text + "\n"
            
            if not text:
                return data

            # 1. Orientador
            # Padroes comuns: Orientador: Nome, Prof. Dr. Nome (Orientador), etc.
            orientador_patterns = [
                r"(?:Orientador[a]?|Advisor)\s*[:]?\s*([A-Z][a-zà-ÿ]+(?:\s+[A-Z][a-zà-ÿ]+)+)",
                r"Orientador[a]?\s*[:]\s*Prof[.\s]*Dr[.\s]*([A-Z][a-zà-ÿ]+(?:\s+[A-Z][a-zà-ÿ]+)+)",
                r"Prof[.\s]*Dr[.\s]*([A-Z][a-zà-ÿ]+(?:\s+[A-Z][a-zà-ÿ]+)+)\s*\(Orientador\)"
            ]
            
            for pattern in orientador_patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    data["orientador"] = self.normalize_author_name(match.group(1).strip())
                    break

            # 2. Resumo
            # Tenta pegar tudo entre RESUMO e PALAVRAS-CHAVE
            resumo_match = re.search(r"(?:RESUMO|Resumo)\s*[:]?\s*(.*?)\s*(?:Palavras[- ]?chave|Keywords|Palabras[- ]?clave|ABSTRACT|SUMÁRIO|INTRODUÇÃO)", text, re.IGNORECASE | re.DOTALL)
            if resumo_match:
                data["resumo"] = resumo_match.group(1).strip()
            
            # 3. Palavras-chave
            kw_match = re.search(r"(?:Palavras[- ]?chave|Keywords|Palabras[- ]?clave)[:\s]*\s*([^.\n]*)", text, re.IGNORECASE | re.DOTALL)
            if kw_match:
                data["palavras_chave"] = self.normalize_keywords(kw_match.group(1).strip())

            return data
        except Exception as e:
            print(f"Erro ao processar PDF {pdf_path}: {e}")
            return data

    def _process_category(self, category_url: str, existing_urls: set) -> List[Dict[str, Any]]:
        results = []
        current_url = category_url
        
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        while current_url:
            try:
                resp = requests.get(current_url, timeout=30, verify=False, headers=headers)
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, "html.parser")
            except Exception as e:
                print(f"Erro ao acessar categoria {current_url}: {e}")
                break
                
            fileboxes = soup.find_all("div", class_="pd-filebox")
            if not fileboxes:
                break
                
            for box in fileboxes:
                # Extrair Titulo e Autor do link principal
                title_link = box.select_one(".pd-float a")
                if not title_link: continue
                
                raw_text = title_link.get_text(strip=True)
                
                autor_raw = "N/A"
                titulo_raw = raw_text
                
                # 1. Separado por _
                if "_" in raw_text:
                    parts = raw_text.split("_", 1)
                    autor_raw = parts[0].strip()
                    titulo_raw = parts[1].strip()
                # 2. Separado por . (ponto seguido de espaço)
                elif ". " in raw_text:
                    parts = raw_text.split(". ", 1)
                    autor_raw = parts[0].strip()
                    titulo_raw = parts[1].strip()
                # 3. Diferença de case (AUTOR EM MAIÚSCULO título em minúsculo)
                else:
                    # Busca a transição de um bloco de maiúsculas para o primeiro caractere minúsculo
                    # Regex: busca um bloco de pelo menos 5 chars (letras grandes, espaços, vírgulas) 
                    # seguido de espaço(s) e algo que comece com letra minúscula.
                    match_case = re.search(r"^([A-ZÀ-Ÿ\s,\.\-]{5,})\s+([a-zà-ÿ].*)$", raw_text)
                    if match_case:
                        autor_raw = match_case.group(1).strip()
                        titulo_raw = match_case.group(2).strip()
                
                # Limpeza e Capitalização do Título
                if titulo_raw and titulo_raw != "N/A":
                    # Remove pontos residuais no início e capitaliza
                    titulo_raw = re.sub(r"^[._\s\-]+", "", titulo_raw).strip()
                    if titulo_raw:
                        titulo_raw = titulo_raw[0].upper() + titulo_raw[1:]
                
                # Link do PDF
                download_btn = box.select_one(".pd-button-download a")
                pdf_url = None
                if download_btn:
                    pdf_url = download_btn.get("href")
                    if pdf_url and not pdf_url.startswith("http"):
                        pdf_url = self.domain + pdf_url

                # Verificar duplicados pelo titulo normalizado
                title_norm = titulo_raw.lower().strip()
                if title_norm in existing_urls:
                    continue
                
                # Ano (tentar pegar da URL da categoria ou do texto)
                ano = None
                ano_match = re.search(r"20\d{2}", current_url)
                if ano_match:
                    ano = int(ano_match.group(0))
                
                publication = {
                    "tipo_documento": "Dissertação",
                    "autor": self.normalize_author_name(autor_raw),
                    "titulo": titulo_raw,
                    "orientador": None,
                    "coorientador": "N/A",
                    "assuntos": None,
                    "autores_secundarios": "",
                    "link_pdf": pdf_url,
                    "palavras_chave": None,
                    "fonte_url": current_url,
                    "ano": ano,
                    "caminho_local": None,
                    "resumo": None,
                    "referencia": None,
                }

                # Download e extração avançada do PDF
                if pdf_url:
                    local_path = self.download_pdf(pdf_url, titulo_raw)
                    if local_path:
                        publication["caminho_local"] = local_path
                        pdf_data = self._extract_from_pdf(local_path)
                        publication["resumo"] = pdf_data["resumo"]
                        publication["palavras_chave"] = pdf_data["palavras_chave"]
                        publication["assuntos"] = pdf_data["palavras_chave"]
                        if pdf_data["orientador"]:
                            publication["orientador"] = pdf_data["orientador"]

                # Gerar Referencia
                if publication["autor"] and publication["titulo"] and publication["ano"]:
                    try:
                        name_parts = publication["autor"].split()
                        surname = name_parts[-1].upper()
                        first_names = " ".join(name_parts[:-1])
                        publication["referencia"] = f"{surname}, {first_names}. {publication['titulo']}. {publication['ano']}."
                    except:
                        pass
                
                results.append(publication)
                existing_urls.add(title_norm)

            # Paginação dentro da categoria
            current_url = None
            pagination = soup.select_one(".pagination")
            if pagination:
                next_link = pagination.find("a", title="Próximo") or pagination.find("a", text=re.compile(r"Próximo|Next|>"))
                if next_link:
                    href = next_link.get("href")
                    if href:
                        current_url = self.domain + href if not href.startswith("http") else href

        return results

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UEMG Scraper — Iniciando\n{'='*60}\n")
        
        all_publications = []
        existing_urls = existing_urls or set()
        
        # 1. Obter categorias (anos)
        categories = self._get_category_links()
        print(f"Encontradas {len(categories)} categorias de anos.")
        
        # 2. Processar cada categoria
        for cat_url in categories:
            print(f"Processando categoria: {cat_url}")
            results = self._process_category(cat_url, existing_urls)
            all_publications.extend(results)
            print(f"  -> {len(results)} novas publicações encontradas.")

        print(f"\nScraping concluído. {len(all_publications)} novas publicações extraídas para UEMG.")
        return all_publications
