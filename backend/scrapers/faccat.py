import os
import re
import requests
import pdfplumber
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any

from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class FaccatScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "FACCAT"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional"
        self.sigla = "PPGDR"
        self.region = "Sul"
        self.base_url = "https://www2.faccat.br/portal/?q=mestradodr"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs_faccat")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    def _get_google_drive_download_link(self, url: str) -> str:
        if 'drive.google.com' not in url:
            return url
            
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
        if not url:
            return None
            
        download_url = self._get_google_drive_download_link(url)
        
        clean_title = "".join([c for c in title if c.isalnum() or c in (' ', '_')]).strip().replace(" ", "_")
        filename = f"{clean_title[:100]}.pdf"
        filepath = os.path.join(self.download_dir, filename)
        
        if os.path.exists(filepath):
            return filepath
            
        try:
            response = requests.get(download_url, stream=True, verify=False, timeout=60)
            if response.status_code == 200:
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

            resumo_match = re.search(r"(?:RESUMO|Resumo)\s*[:]?\s*(.*?)\s*(?:Palavras[- ]?Chave|Keywords|Palabras[- ]?clave|ABSTRACT|SUMÁRIO|INTRODUÇÃO)", text, re.IGNORECASE | re.DOTALL)
            if resumo_match:
                resumo = resumo_match.group(1).strip()
            
            kw_match = re.search(r"(?:Palavras[- ]?Chave|Keywords)[:\s]*\s*([^.]*)", text, re.IGNORECASE | re.DOTALL)
            if kw_match:
                palavras_chave = kw_match.group(1).strip()

            return resumo, palavras_chave

        except Exception as e:
            print(f"Error extracting data from PDF {pdf_path}: {e}")
            return None, None

    @staticmethod
    def _clean_text(text: str) -> str:
        """
        Limpa o texto removendo espaços extras e normalizando a codificação unicode.
        """
        import unicodedata
        if not text:
            return ""
        return unicodedata.normalize("NFKC", text).strip()

    def _extract_theses(self, html_content: bytes, source_url: str) -> List[Dict[str, Any]]:
        """
        Analisa o conteúdo HTML da página informada e extrai as informações 
        em uma lista de dicionários.
        """
        soup = BeautifulSoup(html_content, 'html.parser')
        trabalhos: List[Dict[str, Any]] = []
        
        # Busca a div específica onde os dados estão contidos
        container = soup.find(id="double-field-second-20")
        if not container:
            print("Aviso: Contêiner de dados principal não encontrado no HTML fornecido.")
            return trabalhos
            
        # Limpar quebras de linha irregulares do HTML original adicionando espaços
        for element in container.descendants:
            if element.name in ['br', 'p', 'div', 'span']:
                element.insert_after(' ')
                
        raw_text = self._clean_text(container.get_text(' ', strip=True))

        # O formato da página é irregular, então usamos expressões regulares
        # para separar cada dissertação por aluno.
        pieces = re.split(r'(?i)\s*alun[oa]s?\s*:\s*', raw_text)
        links = container.find_all("a")

        if not pieces or len(pieces) < 2:
            return trabalhos

        # O primeiro pedaço de texto antes do primeiro aluno é o título da primeira dissertação.
        titulos = [pieces[0].strip()]
        
        # Remove o cabeçalho 'DISSERTAÇÕES', caso tenha sido capiturado junto do título.
        titulos[0] = re.sub(r'(?i)^DISSERTA\w*ÕES?\s*[-–]?\s*', '', titulos[0]).strip()

        for i in range(1, len(pieces)):
            piece = pieces[i]
            
            # 1. Separar Autor do resto da dissertação atual
            orientador_split = re.split(r'(?i)\s*orientador[a-z]*(?:\([a-z]\))?\s*:\s*', piece)
            if len(orientador_split) < 2:
                continue
            autor = orientador_split[0].strip()
            rest1 = orientador_split[1]
            
            # 2. Separar Orientador usando a data como âncora
            data_split = re.split(r'(?i)\s*D\s*ata\s+d[ea]\s+defesa\s*:\s*', rest1)
            if len(data_split) < 2:
                continue
            orientador = data_split[0].strip()
            # Remover prefixos acadêmicos (Profa., Profª., Prof., Dra., Drª., Dr.) - ponto final opcional
            orientador = re.sub(r'(?i)\b(Profa|Prof[ªa]|Prof|Dra|Dr[ªa]|Dr)\.?\s*', '', orientador).strip()
            rest2 = data_split[1]
            
            # 3. Extrair a data (primeira palavra após a âncora) e encontrar próximo título
            data_defesa = rest2.split()[0] if rest2.split() else ""
            
            if i < len(pieces) - 1:
                if 'Clique aqui' in rest2:
                    next_t = rest2.split('acessar a dissertação')[-1].strip()
                elif 'Título:' in rest2:
                    next_t = rest2.split('Título:')[-1].strip()
                else:
                    next_t = rest2[len(data_defesa):].strip()
                    
                # Limpa lixo comum presente nos relatórios, como 'Título: ' ou pontuações avulsas
                next_t = re.sub(r'(?i)^t[íi]tulo\s*:\s*', '', next_t).strip()
                next_t = next_t.lstrip('. -').strip()
                titulos.append(next_t)

            # 4. Encontrar o último ano válido referente apenas à dissertação atual
            search_area = rest2.split('Clique aqui')[0] if 'Clique aqui' in rest2 else rest2[:50]
            ano_match = re.search(r'\d{4}', search_area)
            ano = int(ano_match.group(0)) if ano_match else 0
            
            # 5. Adquirir a URL de acesso do PDF
            link_href = links[i-1]["href"] if (i-1) < len(links) else ""
            link_pdf = ("https://www2.faccat.br" + link_href) if link_href.startswith("/") else link_href
            print(f"Link PDF {i}: {link_pdf}")

            trabalhos.append({
                "tipo_documento": "Dissertação",
                "autor": self.normalize_author_name(autor),
                "titulo": titulos[i-1],
                "orientador": self.normalize_author_name(orientador),
                "coorientador": "",       
                "palavras_chave": "N/A", 
                "link_pdf": link_pdf,
                "fonte_url": source_url,
                "ano": ano,
                "resumo": "N/A"         
            })
            
        return trabalhos

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}")
        print(f"  FACCAT Scraper — Iniciando")
        print(f"{'='*60}\n")
        
        print(f"Acessando página: {self.base_url}...")
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        trabalhos = []
        try:
            resposta = requests.get(self.base_url, headers=headers)
            resposta.raise_for_status()
            print(f"Página acessada com sucesso (Código de Status: {resposta.status_code}).")

            todas_teses = self._extract_theses(resposta.content, self.base_url)
            
            from tqdm import tqdm
            # Filter if already exists
            existing_urls = existing_urls or set()
            print(f"Total dissertações encontradas: {len(todas_teses)}. Verificando novos títulos e baixando PDFs para extração de resumo e palavras-chave...")
            
            for t in tqdm(todas_teses, desc="Processando"):
                if t.get("titulo"):
                    title_norm = t["titulo"].strip().lower()
                    if title_norm in existing_urls:
                        continue
                        
                    # Gerar Referência ABNT
                    if t.get('autor') and t.get('titulo') and t.get('ano'):
                        try:
                            parts = t['autor'].split()
                            if parts:
                                surname = parts[-1].upper()
                                first_names = " ".join(parts[:-1])
                                t['referencia'] = f"{surname}, {first_names}. {t['titulo']}. {t['ano']}."
                        except Exception:
                            t['referencia'] = None
                    else:
                        t['referencia'] = None

                    # Extração do PDF
                    link_pdf = t.get('link_pdf')
                    if link_pdf:
                        pdf_path = self.download_pdf(link_pdf, t['titulo'])
                        if pdf_path:
                            t['caminho_local'] = pdf_path
                            resumo, keywords = self.extract_from_pdf(pdf_path)
                            if resumo:
                                t['resumo'] = resumo
                            if keywords:
                                t['palavras_chave'] = keywords
                                
                    trabalhos.append(t)
            
            print(f"\nScraping concluído. {len(trabalhos)} novas publicações extraídas.")
            
        except requests.RequestException as e:
            print(f"Ocorreu um erro ao buscar a página: {e}")
            
        return trabalhos
