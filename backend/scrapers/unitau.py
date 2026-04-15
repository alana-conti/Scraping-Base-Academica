import os
import re
import requests
import urllib3
import pdfplumber
import io
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm
import concurrent.futures
from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UnitauScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UNITAU"
        self.base_url = "https://biblioteca.sophia.com.br/terminalri/726"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs", "unitau")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)
            
        # Definimos tanto as Coleções quanto os Termos de Busca para cobertura total
        self.searches = [
            # Coleções Diretas (Terminal 726)
            {"id": 9, "name": "Programa de Pós-graduação em Gestão e Desenvolvimento Regional", "type": "programa"},
            {"id": 24, "name": "Programa de Pós-graduação em Planejamento e Desenvolvimento Regional", "type": "programa"},
            {"id": 54, "name": "Programa de Pós-graduação em Gestão e Desenvolvimento Regional", "type": "programa"},
            {"id": 57, "name": "Programa de Pós-graduação em Planejamento e Desenvolvimento Regional", "type": "programa"},
            # Buscas Avançadas (Como tínhamos antes)
            {"query": "Gestão e Desenvolvimento Regional", "name": "Programa de Pós-graduação em Gestão e Desenvolvimento Regional", "type": "avancada"},
            {"query": "Planejamento e Desenvolvimento Regional", "name": "Programa de Pós-graduação em Planejamento e Desenvolvimento Regional", "type": "avancada"}
        ]
        
        # Manter compatibilidate com scripts externos que filtram ppgs
        self.ppgs = self.searches
        self.ppg_name = self.searches[0]["name"]

    def _get_guid(self) -> str:
        """Obtains a session GUID from the home page."""
        try:
            response = requests.get(self.base_url, verify=False, timeout=30)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 1. Try hidden input
            guid_input = soup.find('input', {'id': 'Guid'}) or soup.find('input', {'name': 'Guid'})
            if guid_input and guid_input.get('value'):
                return guid_input['value']
            
            # 2. Try regex in any link or text
            match = re.search(r'guid=([a-zA-Z0-9\-]+)', response.text, re.I)
            if match:
                return match.group(1)
        except Exception as e:
            print(f"Erro ao obter GUID: {e}")
        return ""

    def _extract_details(self, url: str, skip_pdf_verify: bool = False) -> Optional[Dict[str, Any]]:
        """Extracts publication details from a detail page."""
        try:
            res = requests.get(url, verify=False, timeout=30)
            soup = BeautifulSoup(res.text, 'html.parser')
            
            dados = {
                "titulo": None,
                "autor": None,
                "ano": None,
                "palavras_chave": None,
                "resumo": None,
                "orientador": None,
                "coorientador": None,
                "link_pdf": None,
                "fonte_url": url,
                "tipo_documento": None,
                "referencia": None,
                "caminho_local": None
            }
            
            # 1. Try Meta Tags first (Standard for Sophia)
            meta_map = {
                "citation_title": "titulo",
                "citation_author": "autor",
                "citation_date": "ano",
                "citation_keywords": "palavras_chave"
            }
            
            for meta in soup.find_all('meta'):
                name = meta.get('name')
                content = meta.get('content')
                if name in meta_map and content:
                    field = meta_map[name]
                    if field == "ano":
                        match = re.search(r'\d{4}', content)
                        dados[field] = int(match.group(0)) if match else None
                    else:
                        dados[field] = content

            # 2. Extract Resumo (prioritize full text div)
            resumo_label = soup.find('label', string=re.compile(r'Resumo', re.I))
            if resumo_label:
                # Sophia often puts the full text in a div with 'texto-completo' class (hidden by display-none)
                # while 'texto-truncado' is visible.
                resumo_div = resumo_label.find_next('div', class_='texto-completo')
                if resumo_div:
                    dados["resumo"] = resumo_div.get_text(strip=True)
                else:
                    # Fallback to next p
                    resumo_p = resumo_label.find_next('p', class_='text-justify')
                    if resumo_p:
                        dados["resumo"] = resumo_p.get_text(strip=True)
            
            # Clean "Resumo: " prefix if present
            if dados["resumo"]:
                dados["resumo"] = re.sub(r'^Resumo:\s*', '', dados["resumo"], flags=re.I).strip()

            # 3. Extract Orientador & Coorientador (robustly from div-texto-longo or Nota geral)
            # Find all text blocks that might contain advisor info
            for div in soup.find_all('div', class_='div-texto-longo'):
                text_p = div.find('p', class_='texto-completo')
                if not text_p: continue
                content = text_p.get_text(strip=True)
                
                # Check for Advisor/Co-advisor labels
                if any(k in content for k in ['Orientador', 'Orientadora', 'Orientação', 'Coorientador']):
                    # Handle cases where they might be on same line: 
                    # "Orientador: Name1. Coorientador: Name2"
                    # Split using positive lookahead for Coorientador
                    parts = re.split(r'(?=Coorientador(?:a)?\s*[:\-])', content, flags=re.I)
                    
                    for part in parts:
                        if re.search(r'Orienta(?:dor|dora|ção|cao)\s*[:\-]', part, re.I):
                            # Clean label and normalize
                            raw = re.sub(r'Orienta(?:dor|dora|ção|cao)\s*[:\-]\s*', '', part, flags=re.I).strip()
                            # Extra aggressive cleaning for titles like ": Prof Dr " if they persisted

            # 3. Orientador / Coorientador
            labels = soup.find_all('label', string=re.compile(r'orientador|orientação', re.I))
            for label in labels:
                p_tag = label.find_next('p')
                if p_tag:
                    raw = p_tag.get_text(strip=True)
                    # Use regex to split Orientador and Coorientador on same line
                    if 'coorientador' in raw.lower() or 'coorientação' in raw.lower():
                        parts = re.split(r'coorientador[a]?[:\s]*|coorientação[:\s]*', raw, flags=re.IGNORECASE)
                        if len(parts) > 1:
                            # Part 0 is Orientador
                            raw_orientador = self._clean_title_names(parts[0])
                            if raw_orientador: dados["orientador"] = self.normalize_author_name(raw_orientador)
                            # Part 1 is Coorientador
                            raw_coorientador = self._clean_title_names(parts[1])
                            if raw_coorientador: dados["coorientador"] = self.normalize_author_name(raw_coorientador)
                    else:
                        cleaned = self._clean_title_names(raw)
                        if cleaned: dados["orientador"] = self.normalize_author_name(cleaned)

            # 4. Material Type (Check if it's Tese or Dissertação)
            material = soup.find('label', string=re.compile(r'Material', re.I))
            if material:
                p = material.find_next('p')
                if p:
                    text = p.get_text(strip=True).lower()
                    if 'tese' in text: dados["tipo_documento"] = "Tese"
                    else: dados["tipo_documento"] = "Dissertação"

            # 5. PDF Link (Sophia specific structure if meta failed)
            if not dados["link_pdf"]:
                pdf_div = soup.find('div', class_='midias-acervo')
                if pdf_div:
                    a_tag = pdf_div.find('a', href=re.compile(r'\.pdf', re.I))
                    if a_tag:
                        pdf_url = a_tag['href']
                        if not pdf_url.startswith('http'):
                            pdf_url = f"https://biblioteca.sophia.com.br{pdf_url}"
                        dados["link_pdf"] = pdf_url

            # Normalize fields
            if dados["autor"]: dados["autor"] = self.normalize_author_name(dados["autor"])
            if dados["palavras_chave"]: dados["palavras_chave"] = self.normalize_keywords(dados["palavras_chave"])
            
            if not dados["titulo"]:
                h1_title = soup.find('h1', class_='titulo')
                if h1_title: dados["titulo"] = h1_title.get_text(strip=True)

            # Title cleaning
            if dados["titulo"]:
                # Remove [recurso eletrônico] and similar noise
                dados["titulo"] = re.sub(r'\[recurso eletrônico\]', '', dados["titulo"], flags=re.I).strip()
                # Clean up any resulting double spaces or trailing punctuation
                dados["titulo"] = re.sub(r'\s+', ' ', dados["titulo"]).strip()

            # Download PDF
            if dados["link_pdf"] and dados["titulo"]:
                dados["caminho_local"] = self.download_pdf(dados["link_pdf"], dados["titulo"])

            # Generate Reference
            if dados["autor"] and dados["titulo"] and dados["ano"]:
                try:
                    name_parts = dados["autor"].split()
                    surname = name_parts[-1].upper()
                    rest = " ".join(name_parts[:-1])
                    dados["referencia"] = f"{surname}, {rest}. {dados['titulo']}. {dados['ano']}."
                except:
                    pass

            # PPG Verification via PDF
            dados["verified_ppg"] = None
            if not skip_pdf_verify and dados["caminho_local"]:
                dados["verified_ppg"] = self._verify_ppg_from_pdf(dados["caminho_local"])

            return dados
        except Exception as e:
            print(f"Erro ao extrair detalhes de {url}: {e}")
        return None

    def _verify_ppg_from_pdf(self, pdf_path: str) -> Optional[str]:
        """Extrai texto e identifica o PPG com proteção de timeout para não travar o scraper."""
        if not pdf_path or not os.path.exists(pdf_path):
            return None
            
        filename = os.path.basename(pdf_path)
        
        # Função interna para ser executada com timeout
        def process_pdf():
            text = ""
            with pdfplumber.open(pdf_path) as pdf:
                # Geralmente o PPG está nas 3 primeiras páginas (capa/rosto)
                num_pages = len(pdf.pages)
                pages_to_scan = min(num_pages, 3)
                for i in range(pages_to_scan):
                    page_text = pdf.pages[i].extract_text()
                    if page_text:
                        text += page_text + "\n"
            return text

        try:
            # Limite de 15 segundos para processar o PDF (diminuído para evitar travamento)
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(process_pdf)
                text = future.result(timeout=15)
            
            if not text:
                return None

            # Identificar PPG
            for ppg in self.ppgs:
                if ppg["query"].lower() in text.lower():
                    return ppg["name"]
            
            # Verificações adicionais
            text_lower = text.lower()
            if "gestão" in text_lower and "desenvolvimento regional" in text_lower:
                return "Programa de Pós-graduação em Gestão e Desenvolvimento Regional"
            if "planejamento" in text_lower and "desenvolvimento regional" in text_lower:
                return "Programa de Pós-graduação em Planejamento e Desenvolvimento Regional"

            return None
        except concurrent.futures.TimeoutError:
            print(f"  [AVISO] Timeout ao processar PDF {filename} (pulando verificação).")
            return None
        except Exception as e:
            print(f"  [AVISO] Erro ao ler PDF {filename}: {e}")
            return None

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            # Clean filename
            clean_title = "".join(c for c in title if c.isalnum() or c == " ").strip().replace(" ", "_")[:100]
            filename = f"UNITAU_{clean_title}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
            if os.path.exists(filepath):
                return filepath
                
            response = requests.get(url, verify=False, timeout=60, stream=True)
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk: f.write(chunk)
                return filepath
        except Exception as e:
            print(f"Erro ao baixar PDF para {title}: {e}")
        return None

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UNITAU Scraper — Iniciando Coleta de Precisão\n{'='*60}\n")
        existing_urls = existing_urls or set()
        guid = self._get_guid()
        if not guid:
            print("Não foi possível obter um GUID da sessão.")
            return []

        results = []
        
        for search in self.searches:
            ppg_name = search["name"]
            stype = search["type"]
            print(f"\n>>> Executando {stype.upper()}: {ppg_name} " + (f"(ID {search['id']})" if stype == 'programa' else f"(Termo: {search['query']})"))
            
            session = requests.Session()
            session.verify = False
            
            try:
                current_guid = guid
                
                if stype == "programa":
                    # Entrada direta pela coleção
                    search_url = f"{self.base_url}/Busca/Programa?codigo={search['id']}&guid={guid}"
                    search_res = session.get(search_url, timeout=30)
                    match_guid = re.search(r'guid=([^&]+)', search_res.url)
                    if match_guid:
                        current_guid = match_guid.group(1)
                else:
                    # Busca Avançada (Booleana)
                    search_page_url = f"{self.base_url}/Busca/Avancada?guid={guid}"
                    res = session.get(search_page_url, timeout=30)
                    soup = BeautifulSoup(res.text, 'html.parser')
                    token = soup.find('input', {'name': '__RequestVerificationToken'})['value'] if soup.find('input', {'name': '__RequestVerificationToken'}) else ""
                    
                    payload = {
                        "__RequestVerificationToken": token,
                        "Guid": guid,
                        "TextoBuscaBooleana1": search["query"],
                        "TipoBuscaBooleana1": "0",  # Todos os campos
                        "OperadorBooleano1": "0",   # E
                        "MaterialSet": ["9", "7"],  # Dissertação, Tese
                    }
                    search_res = session.post(search_page_url, data=payload, timeout=30)
                    match_guid = re.search(r'guid=([^&]+)', search_res.url)
                    if match_guid:
                        current_guid = match_guid.group(1)
                
                # Acessa a página de resultados com o GUID atualizado
                first_list_url = f"{self.base_url}/Resultado/Listar?guid={current_guid}&paginaAtiva=1"
                list_res = session.get(first_list_url, timeout=30)
                list_soup = BeautifulSoup(list_res.text, 'html.parser')
                
                # Detectar total de registros (ex: "135 registros encontrados")
                total_count = 0
                header_div = list_soup.find('div', class_='cabecalho-resultado-busca')
                if header_div and header_div.has_attr('data-total-registros'):
                    try:
                        total_count = int(header_div['data-total-registros'])
                    except: pass
                
                if total_count == 0:
                    # Fallback para busca textual no parágrafo do cabeçalho
                    p_header = list_soup.find('div', class_='cabecalho-resultado-busca').find('p') if header_div else None
                    if not p_header:
                        p_header = list_soup.find('p', string=re.compile(r'registros encontrados', re.I))
                    
                    if p_header:
                        match = re.search(r'(\d+)', p_header.get_text())
                        if match:
                            total_count = int(match.group(1))
                
                if total_count == 0:
                    print(f"Nenhum registro encontrado para {ppg_name}.")
                    continue
                
                print(f"Total de registros encontrados no sistema: {total_count}")
                
                # Calcula quantidade de páginas para renderizar TUDO em uma única tela
                # SophIA renderiza 20 por página. Usando quantidadePaginas=X ele traz X*20 registros.
                paginas_necessarias = (total_count // 20) + 1
                
                mass_list_url = f"{self.base_url}/Resultado/Listar?guid={current_guid}&paginaAtiva=1&quantidadePaginas={paginas_necessarias}"
                print(f"Solicitando renderização em massa ({paginas_necessarias} páginas)...")
                
                mass_res = session.get(mass_list_url, timeout=40)
                mass_soup = BeautifulSoup(mass_res.text, 'html.parser')
                
                fichas = mass_soup.find_all('div', class_='ficha-acervo-detalhe')
                print(f"Renderizados {len(fichas)} registros. Iniciando filtragem e extração...")
                
                count_saved = 0
                for ficha in tqdm(fichas, desc="Extraindo detalhes"):
                    title_tag = ficha.find('p', class_='titulo').find('a')
                    if not title_tag: continue
                    
                    titulo = title_tag.get_text(strip=True)
                    detail_url = title_tag['href']
                    if not detail_url.startswith('http'):
                        detail_url = f"https://biblioteca.sophia.com.br{detail_url}"
                    
                    if titulo.lower().strip() in existing_urls:
                        continue
                    
                    # Ignorar publicações específicas solicitadas pelo usuário (IDs: 315444, 356172)
                    if any(x in detail_url for x in ["/315444", "/356172"]):
                        tqdm.write(f"  [INFO] Ignorando publicação bloqueada: {titulo[:50]}...")
                        continue
                    
                    # Lógica de Bypass solicitada para a publicação 22 do PPG Gestão
                    # (Indice 21 se contarmos do 0, mas usamos count_saved + 1 para ser intuitivo)
                    should_skip_pdf = False
                    if "Gestão" in ppg_name and (count_saved + 1) == 22:
                        tqdm.write(f"  [INFO] Bypassing PDF verification for publication 22 (Gestão): {titulo[:100]}...")
                        should_skip_pdf = True

                    try:
                        # Extrair detalhes (com opção de pular verificação PDF)
                        dados = self._extract_details(detail_url, skip_pdf_verify=should_skip_pdf)
                        if dados:
                            # Logic to trust PDF verification if available
                            if dados.get("verified_ppg"):
                                if dados["verified_ppg"] != ppg_name:
                                    # Print only if correcting, to keep console clean
                                    tqdm.write(f"  [CORREÇÃO] PDF indica: {dados['verified_ppg']}")
                                dados["ppg_name"] = dados["verified_ppg"]
                            else:
                                # Fallback to search category
                                dados["ppg_name"] = ppg_name
                                
                            results.append(dados)
                            count_saved += 1
                    except Exception as loop_e:
                        tqdm.write(f"  [ERRO] Falha ao processar registro: {titulo[:50]}... -> {loop_e}")
                        continue
                
                print(f"PPG {ppg_name} finalizado: {count_saved} registros válidos de {total_count} totais.")
                        
            except Exception as e:
                print(f"Erro ao processar PPG {ppg_name}: {e}")

        print(f"\nScraping concluído. {len(results)} novas publicações extraídas para UNITAU.")
        return results
