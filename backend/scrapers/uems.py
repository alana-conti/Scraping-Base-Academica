import requests
from bs4 import BeautifulSoup
import re
import os
import time
import pdfplumber
from typing import List, Dict, Any
from .base import BaseScraper
import urllib3

# Suppress insecure request warnings if necessary
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UemsScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UEMS"
        self.ppg_name = "Desenvolvimento Regional e de Sistemas Produtivos"
        self.base_url = "https://www.uems.br/ppg/ppgdrs/Banco-de-Teses-e-Dissertacoes"
        self.program_id = 30  # Actual ID in database for this program name
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs_uems")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    def _get_google_drive_download_link(self, url: str) -> str:
        """
        Converts a Google Drive view link to a direct download link.
        """
        if 'drive.google.com' not in url:
            return url
            
        # Extract file ID - handles /file/d/[ID]/view or ?id=[ID]
        match = re.search(r'/file/d/([^/]+)/', url)
        if match:
            file_id = match.group(1)
            return f"https://drive.google.com/uc?export=download&id={file_id}"
            
        match_id = re.search(r'id=([^&]+)', url)
        if match_id:
            file_id = match_id.group(1)
            return f"https://drive.google.com/uc?export=download&id={file_id}"
            
        return url

    def download_pdf(self, url: str, title: str) -> str:
        """
        Downloads a PDF from a given URL with support for Google Drive.
        """
        if not url:
            return None
            
        download_url = self._get_google_drive_download_link(url)
        
        # Clean title for filename
        clean_title = "".join([c for c in title if c.isalnum() or c in (' ', '_')]).strip().replace(" ", "_")
        filename = f"{clean_title[:100]}.pdf"
        filepath = os.path.join(self.download_dir, filename)
        
        if os.path.exists(filepath):
            return filepath
            
        try:
            response = requests.get(download_url, stream=True, verify=False, timeout=60)
            if response.status_code == 200:
                # Read a bit to check if it's a PDF
                content_prefix = response.raw.read(1024)
                
                if b'%PDF' in content_prefix or 'application/pdf' in response.headers.get('Content-Type', '').lower():
                    with open(filepath, 'wb') as f:
                        f.write(content_prefix)
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)
                    return filepath
        except Exception as e:
            print(f"Error downloading PDF from {url}: {e}")
            
        return None

    def extract_from_pdf(self, pdf_path: str) -> (str, str):
        """
        Extracts 'Resumo' and 'Palavras-chave' from the first 10 pages of a PDF.
        """
        if not pdf_path or not os.path.exists(pdf_path):
            return None, None
            
        try:
            text = ""
            with pdfplumber.open(pdf_path) as pdf:
                end_page = min(len(pdf.pages), 10)
                for i in range(end_page):
                    page_text = pdf.pages[i].extract_text()
                    if page_text:
                        text += page_text + "\n"
            
            if not text:
                return None, None

            resumo = None
            palavras_chave = None

            # Resumo extraction
            resumo_match = re.search(r"(?:RESUMO|Resumo)\s*[:]?\s*(.*?)\s*(?:Palavras[- ]?Chave|Keywords|Palabras[- ]?clave|ABSTRACT|SUMÁRIO|INTRODUÇÃO)", text, re.IGNORECASE | re.DOTALL)
            if resumo_match:
                resumo = resumo_match.group(1).strip()
            
            # Keywords extraction
            kw_match = re.search(r"(?:Palavras[- ]?Chave|Keywords)[:\s]*\s*([^.]*)", text, re.IGNORECASE | re.DOTALL)
            if kw_match:
                palavras_chave = kw_match.group(1).strip()

            return resumo, palavras_chave

        except Exception as e:
            print(f"Error extracting data from PDF {pdf_path}: {e}")
            return None, None

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        """
        Executes the scraping process for UEMS PPGDRS.
        """
        if existing_urls is None:
            existing_urls = set()

        print(f"Starting scraper for {self.university_name}...")
        
        try:
            response = requests.get(self.base_url, verify=False, timeout=30)
            response.raise_for_status()
        except Exception as e:
            print(f"Error fetching base URL {self.base_url}: {e}")
            return []

        soup = BeautifulSoup(response.content, 'html.parser')
        content_div = soup.find('div', class_='ck-content-modern')
        
        if not content_div:
            content_div = soup.find('div', class_='ck-content')
            
        if not content_div:
            print("Could not find the main content division.")
            return []

        publications = []
        current_year = None
        entries = []
        current_entry = {}
        
        paragraphs = content_div.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
        
        for p in paragraphs:
            text = p.get_text(strip=True)
            if not text:
                continue
                
            year_match = re.search(r'DEFESAS\s+(\d{4})', text, re.IGNORECASE)
            if year_match:
                current_year = int(year_match.group(1))
                continue
            
            if "Orientador" in text:
                if current_entry.get('titulo') and current_entry.get('autor'):
                    entries.append(current_entry)
                
                current_entry = {
                    'ano': current_year,
                    'tipo_documento': 'Dissertação',
                    'orientador': text.split(':', 1)[1].strip() if ':' in text else text,
                    'fonte_url': self.base_url, # Fallback, link inside link is better
                    'link_pdf': None,
                    'coorientador': 'N/A',
                    'autores_secundarios': ""
                }
                continue
                
            if "Egresso" in text:
                author_raw = text.split(':', 1)[1].strip() if ':' in text else text
                current_entry['autor'] = self.normalize_author_name(author_raw)
                continue
                
            if "Título" in text:
                title_raw = text.split(':', 1)[1].strip() if ':' in text else text
                current_entry['titulo'] = title_raw
                continue
                
            if "Link" in text:
                link_tag = p.find('a')
                if link_tag and link_tag.get('href'):
                    current_entry['fonte_url'] = link_tag.get('href')
                    current_entry['link_pdf'] = link_tag.get('href')
                elif "http" in text:
                    url_match = re.search(r'(https?://[^\s<>]+)', text)
                    if url_match:
                        current_entry['fonte_url'] = url_match.group(1)
                        current_entry['link_pdf'] = url_match.group(1)
                continue

        if current_entry.get('titulo') and current_entry.get('autor'):
            entries.append(current_entry)

        # Process entries and extract PDF data
        for entry in tqdm(entries, desc="Processando"):
            title_orig = entry.get('titulo', '')
            title_norm = title_orig.strip().lower()
            
            if title_norm in existing_urls:
                continue
                
            if title_orig:
                entry['titulo'] = title_orig.strip().capitalize()
            
            # --- Gerar Referência ABNT ---
            if entry.get('autor') and entry.get('titulo') and entry.get('ano'):
                try:
                    parts = entry['autor'].split()
                    if parts:
                        surname = parts[-1].upper()
                        first_names = " ".join(parts[:-1])
                        entry['referencia'] = f"{surname}, {first_names}. {entry['titulo']}. {entry['ano']}."
                except Exception:
                    entry['referencia'] = None

            url = entry.get('link_pdf') or entry.get('fonte_url')
            if url and "drive.google.com" in url:
                pdf_path = self.download_pdf(url, entry['titulo'])
                if pdf_path:
                    entry['caminho_local'] = pdf_path
                    resumo, keywords = self.extract_from_pdf(pdf_path)
                    entry['resumo'] = resumo
                    entry['palavras_chave'] = keywords
                else:
                    entry['resumo'] = None
                    entry['palavras_chave'] = None
            
            publications.append(entry)

        print(f"Successfully processed {len(publications)} records for UEMS.")
        return publications
