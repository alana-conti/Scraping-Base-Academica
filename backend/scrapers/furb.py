import time
import os
import math
import concurrent.futures
import requests
import re
import pdfplumber
from bs4 import BeautifulSoup
from tqdm import tqdm
from urllib.parse import urlencode
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from .base import BaseScraper

class FurbScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "FURB"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional"
        self.base_url = "https://bu.furb.br/consulta/portalConsulta/"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    def _setup_driver(self):
        chrome_options = webdriver.ChromeOptions()
        # chrome_options.add_argument('--headless') 
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=chrome_options)
    
    def download_pdf(self, url, title):
        if not url: return None
        max_retries = 5
        for attempt in range(max_retries):
            try:
                filename = f"{self.clean_filename(title)}.pdf"
                filepath = os.path.join(self.download_dir, filename)
                
                if os.path.exists(filepath):
                    return filepath
                    
                # Aumentado o timeout para 180 segundos para garantir a coleta
                response = requests.get(url, stream=True, verify=False, timeout=180)
                if response.status_code == 200:
                    with open(filepath, 'wb') as f:
                        f.write(response.content)
                    return filepath
                else:
                    print(f"Tentativa {attempt+1} falhou para {url}: Status {response.status_code}")
            except Exception as e:
                print(f"Erro na tentativa {attempt+1} ao baixar PDF {url}: {e}")
            
            if attempt < max_retries - 1:
                # Aumentado o tempo de espera entre tentativas para 5 segundos
                time.sleep(5) 
        return None

    def clean_filename(self, filename):
        return "".join([c for c in filename if c.isalpha() or c.isdigit() or c==' ']).rstrip().replace(" ", "_")

    def extract_from_pdf(self, pdf_path):
        """
        Extrai Resumo e Palavras-Chave do PDF (páginas 4-15).
        Delimitadores: "RESUMO" -> "Palavras-Chave" -> "."
        """
        if not pdf_path or not os.path.exists(pdf_path):
            return None, None
            
        try:
            text = ""
            with pdfplumber.open(pdf_path) as pdf:
                # Limit to pages 4-15 (0-indexed: 3 to 14)
                start_page = 3
                end_page = min(len(pdf.pages), 15)
                for i in range(start_page, end_page):
                    text += pdf.pages[i].extract_text() or ""
            
            if not text:
                return None, None

            resumo = None
            palavras_chave = None

            # Regex for RESUMO and Palavras-Chave
            # Using re.IGNORECASE to handle variations and re.DOTALL for multi-line extraction
            # Boundary 1: RESUMO (start) to Palavras-Chave (end)
            resumo_match = re.search(r"RESUMO\s*(.*?)\s*Palavras[- ]Chave", text, re.IGNORECASE | re.DOTALL)
            if resumo_match:
                resumo = resumo_match.group(1).strip()
                
                # Regra de Limpeza: Se o resumo extraído ainda contém lixo do início do PDF
                # ou se o usuário detectou o padrão de pontos no início do dado extraído.
                # Nota: A regex acima já tenta pegar *após* a palavra RESUMO, 
                # mas se houver múltiplos "RESUMO" ou o texto for ruidoso, limpamos manualmente.
                if resumo.startswith('....') or 'RESUMO' in resumo.upper():
                    # Pega apenas o que vem após a última ocorrência da palavra RESUMO (caso ela tenha vindo no grupo)
                    if 'RESUMO' in resumo.upper():
                        resumo = re.split(r'RESUMO', resumo, flags=re.IGNORECASE)[-1].strip()
                    # Remove pontos iniciais se sobrarem
                    resumo = re.sub(r'^[\.\s]+', '', resumo)
            
            # Boundary 2: Palavras-Chave (start) to the first "."
            kw_match = re.search(r"Palavras[- ]Chave[:s]*\s*([^.]*)", text, re.IGNORECASE | re.DOTALL)
            if kw_match:
                palavras_chave = kw_match.group(1).strip()

            return resumo, palavras_chave

        except Exception as e:
            print(f"Erro ao extrair dados do PDF {pdf_path}: {e}")
            return None, None

    def buscar_links_por_tipo(self, driver, termo_busca, tipo_material_codigo, tipo_material_nome):
        print(f"\n--- Iniciando busca por: {tipo_material_nome} ---")
        payload = {
            'menu': 'avancada', 'pesqNova': 'S', 'tpConsulta1': '2', 'expBusca1': termo_busca,
            'tpOperador1': 'E', 'tpConsulta2': '0', 'expBusca2': '', 'tpOperador2': 'E',
            'tpConsulta3': '0', 'expBusca3': '', 'cdBibDep': 'ALL',
            'tpMaterial': tipo_material_codigo, 'pesqAcervo': 'T'
        }
        base_url_resultados = "https://bu.furb.br/consulta/portalConsulta/pesqAvancada2.php"
        url_busca = f"{base_url_resultados}?{urlencode(payload)}"

        print(f"Navegando para: {url_busca}")
        driver.get(url_busca)

        links_encontrados = []
        pagina_atual = 1
        wait = WebDriverWait(driver, 15)

        while True:
            try:
                print(f"Processando página {pagina_atual} de {tipo_material_nome}...")
                wait.until(EC.presence_of_element_located((By.CLASS_NAME, 'result_search')))
                soup = BeautifulSoup(driver.page_source, 'html.parser')
                links_na_pagina = soup.select('div.result_search a[href*="recuperaMfnCompleto.php"]')

                if not links_na_pagina:
                    if "Nenhum t" in driver.page_source:
                        print(f"Busca por '{tipo_material_nome}' não retornou resultados.")
                    break

                for link in links_na_pagina:
                    url_completa = f"{self.base_url}{link['href']}"
                    links_encontrados.append((url_completa, tipo_material_nome))

                try:
                    pagina_seguinte = pagina_atual + 1
                    link_proxima_pagina = driver.find_element(By.XPATH, f"//a[contains(@href, 'pagina={pagina_seguinte}')]")
                    pagina_atual += 1
                    link_proxima_pagina.click()
                    time.sleep(2)
                except NoSuchElementException:
                    print("Não há mais páginas de resultados.")
                    break
                    
            except TimeoutException:
                print("Tempo limite excedido ou não há mais resultados.")
                break

        return links_encontrados
    def extrair_detalhes_da_pagina(self, driver, url_detalhe, tipo_documento):
        try:
            driver.get(url_detalhe)
            wait = WebDriverWait(driver, 20) # Aumentado para lidar com lentidão
            
            # Aguarda os metadados básicos
            wait.until(EC.presence_of_element_located((By.CLASS_NAME, 'info_obra')))
            
            # Aguarda especificamente a tabela de exemplares (onde fica o PDF)
            # Como nem todos possuem PDF, usamos um try-except curto para não travar o processo
            try:
                wait_pdf = WebDriverWait(driver, 5)
                wait_pdf.until(EC.presence_of_element_located((By.CLASS_NAME, 'exemplar')))
            except:
                pass # Se não carregar em 5s, prosseguimos (pode não ter PDF)

            # Pequena pausa extra para garantir carregamento de scripts AJAX
            time.sleep(2)
            
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            
            # Normalização do tipo
            normalized_tipo = tipo_documento
            if "Disserta" in tipo_documento:
                normalized_tipo = "Dissertação"
            elif "Tese" in tipo_documento:
                normalized_tipo = "Tese"

            # Mapeamento exato para o modelo
            dados_obra = {
                'tipo_documento': normalized_tipo,
                'autor': None,
                'titulo': None,
                'orientador': None,
                'coorientador': 'N/A',
                'assuntos': [],
                'autores_secundarios': [],
                'link_pdf': None,
                'palavras_chave': None,
                'fonte_url': url_detalhe,
                'ano': None,
                'caminho_local': None,
                'resumo': None, # We'll store the extracted abstract here to maintain DB compatibility
                'referencia': None
            }

            info_table = soup.find('table', class_='info_obra')
            if info_table:
                for row in info_table.find_all('tr'):
                    header = row.find('th').get_text(strip=True) if row.find('th') else ''
                    data_cell = row.find('td')
                    if not data_cell: continue
                    value = data_cell.get_text(strip=True)

                    if header == 'Autor': 
                        # Clean Author Name: Remove numbers/symbols, reorder: "lastname, firstname" -> "firstname lastname"
                        raw_author = re.sub(r'[0-9\-\.]', '', value).strip() # Remove numbers, dashes, dots
                        if ',' in raw_author:
                            parts = raw_author.split(',')
                            if len(parts) >= 2:
                                # Reorder: First name (parts[1]) then Surname (parts[0])
                                # Example: "Miranda, Ronaldo Leão de" -> "Ronaldo Leão de Miranda"
                                dados_obra['autor'] = f"{parts[1].strip()} {parts[0].strip()}"
                            else:
                                dados_obra['autor'] = raw_author # Fallback
                        else:
                            dados_obra['autor'] = raw_author

                    elif header == 'Título': 
                        # Clean Title: Remove [recurso eletrônico]
                        raw_title = value.replace('[recurso eletrônico]', '').strip()
                        
                        # Normalize colon spacing: "Word : Description" -> "Word: Description"
                        clean_title = re.sub(r'\s*:\s*', ': ', raw_title)
                        
                        # Apply '/' removal ONLY to the last occurrence if it exists
                        # This avoids cutting off valid parts of titles that use '/' in their names
                        if '/' in clean_title:
                            clean_title = clean_title.rsplit('/', 1)[0].strip()
                        
                        dados_obra['titulo'] = clean_title
                        
                        # Fallback for Year: Look for any 4-digit pattern after the slash '/'
                        if not dados_obra.get('ano'):
                             try:
                                 # Regex explanation:
                                 # \/        : Match literal slash
                                 # .*?       : Match any character (non-greedy)
                                 # (\d{4})   : Capture the first 4-digit number found
                                 year_match = re.search(r"\/.*?(\d{4})", value)
                                 if year_match:
                                      dados_obra['ano'] = int(year_match.group(1))
                             except Exception as e:
                                 print(f"Error extracting year from title: {e}")
                                 pass


                    elif header == 'Imprenta':
                         match = re.search(r'\d{4}', value)
                         if match:
                             dados_obra['ano'] = int(match.group(0))
                    elif header == 'Notas':
                        # Handle Orientador / Orientadora
                        if 'Orientador:' in value or 'Orientadora:' in value:
                            raw_orientador = value.replace('Orientador:', '').replace('Orientadora:', '').strip()
                            if raw_orientador.endswith('.'):
                                raw_orientador = raw_orientador[:-1]
                            dados_obra['orientador'] = raw_orientador.strip()
                            
                        # Handle Coorientador / Coorientadora
                        elif 'Coorientador:' in value or 'Coorientadora:' in value:
                            raw_coorientador = value.replace('Coorientador:', '').replace('Coorientadora:', '').strip()
                            if raw_coorientador.endswith('.'):
                                raw_coorientador = raw_coorientador[:-1]
                            dados_obra['coorientador'] = raw_coorientador.strip()

                    elif header == 'Assunto': dados_obra['assuntos'].append(value)
                    elif header == 'Autor Secundário': dados_obra['autores_secundarios'].append(value)

            dados_obra['assuntos'] = ', '.join(dados_obra['assuntos'])
            dados_obra['autores_secundarios'] = ', '.join(dados_obra['autores_secundarios'])
            
            # --- Extract Referência via Selenium Interaction ---
            try:
                wait = WebDriverWait(driver, 3) # Wait up to 3 seconds for modal
                
                # Check for "Referência" link (generic text search)
                ref_links = driver.find_elements(By.XPATH, "//a[contains(text(), 'Referência')]")
                
                if ref_links:
                    ref_links[0].click()
                    
                    # Wait for "Disponível em:" to appear in the DOM
                    try:
                        wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'Disponível em:')]")))
                    except Exception:
                        pass # Proceed with best effort
                    
                    # Find all elements containing "Disponível em:"
                    # We want the *smallest* container (deepest in DOM) to avoid grabbing the whole body/menu
                    candidates = driver.find_elements(By.XPATH, "//*[contains(text(), 'Disponível em:')]")
                    
                    if candidates:
                        # Filter out empty or invisible elements if possible, 
                        # but mainly pick the one with the shortest text length that is > 10 chars
                        valid_candidates = [c for c in candidates if len(c.text) > 10]
                        
                        if valid_candidates:
                            # The element with minimum text length is likely the specific container
                            best_candidate = min(valid_candidates, key=lambda e: len(e.text))
                            text_source = best_candidate.text
                            
                            # Validate it contains "Disponível em:" just in case
                            if "Disponível em:" in text_source:
                                parts = text_source.split("Disponível em:")
                                citation_text = parts[0].strip()
                                
                                # Cleanup: Remove "Referência" title/header if captured
                                if citation_text.startswith("Referência"):
                                     citation_text = citation_text.replace("Referência", "", 1).strip()
                                
                                # Verify it doesn't contain "expandir/recolher" (menu noise)
                                if "expandir" in citation_text.lower() or "recolher" in citation_text.lower():
                                    # Fallback: Try the second smallest candidate? Use substring? 
                                    # Hopefully min() logic avoided the body/menu container.
                                    # Let's try splitting by newlines and taking the last big chunk?
                                    pass
                                    
                                dados_obra['referencia'] = citation_text
            except Exception as e:
                print(f"Erro ao extrair referência (Selenium): {e}")
                pass
            
            # Final Fallback for Reference
            if not dados_obra.get('referencia') and dados_obra['autor'] and dados_obra['titulo'] and dados_obra['ano']:
                 try:
                    surname = dados_obra['autor'].split()[-1].upper()
                    name = " ".join(dados_obra['autor'].split()[:-1])
                    dados_obra['referencia'] = f"{surname}, {name}. {dados_obra['titulo']}. {dados_obra['ano']}."
                 except:
                    pass

            pdf_tag = soup.select_one('table.exemplar a[href*=".pdf"]')
            if pdf_tag:
                dados_obra['link_pdf'] = pdf_tag['href']
                # Download PDF
                print(f"Baixando PDF: {dados_obra['titulo']}")
                local_path = self.download_pdf(dados_obra['link_pdf'], dados_obra['titulo'])
                dados_obra['caminho_local'] = local_path
                
                # Extrair Resumo e Palavras-Chave do PDF
                if local_path:
                    print(f"Extraindo Resumo e Palavras-Chave do PDF: {dados_obra['titulo']}")
                    resumo, kws = self.extract_from_pdf(local_path)
                    dados_obra['resumo'] = resumo
                    dados_obra['palavras_chave'] = kws

            return dados_obra
        except Exception as e:
            print(f"Erro ao processar o link {url_detalhe}: {e}")
            return None

    def _process_chunk(self, links):
        """
        Process a chunk of links with a dedicated driver instance.
        """
        driver = self._setup_driver()
        results = []
        try:
            for url, tipo in links:
                try:
                    dados = self.extrair_detalhes_da_pagina(driver, url, tipo)
                    if dados:
                        results.append(dados)
                except Exception as e:
                    print(f"Error processing {url}: {e}")
                
        finally:
            driver.quit()
        return results

    def run(self, existing_urls=None, force_update=False):
        self.force_update = force_update
        TERMO_DE_BUSCA = 'desenvolvimento regional'
        TIPOS_A_BUSCAR = {
            'DS': 'Dissertação',
            'TE': 'Tese'
        }
        EXCLUDED_URLS = ["https://bu.furb.br/consulta/portalConsulta/recuperaMfnCompleto.php?menu=avancada&CdMFN=314385"]

        driver = self._setup_driver()
        dados_finais = []
        existing_urls = existing_urls or set()

        try:
            print("Estabelecendo sessão inicial...")
            driver.get(self.base_url)
            time.sleep(2)

            links_com_tipo = []
            for codigo, nome in TIPOS_A_BUSCAR.items():
                links = self.buscar_links_por_tipo(driver, TERMO_DE_BUSCA, codigo, nome)
                links_com_tipo.extend(links)
            
            unique_links = list(set(links_com_tipo))
            
    
            # Filter out existing URLs unless force_update is True
            if hasattr(self, 'force_update') and self.force_update:
                new_links = unique_links
            else:
                new_links = [l for l in unique_links if l[0] not in existing_urls and l[0] not in EXCLUDED_URLS]
                
        finally:
            # Close the initial driver used for searching
            driver.quit()

        print(f"\nTotal encontrado: {len(unique_links)}. Novos/Forçados para processar: {len(new_links)}")
        
        if not new_links:
            print("Nenhum item novo para coletar.")
            return []

        # Parallel Processing
        num_workers = 5
        chunk_size = math.ceil(len(new_links) / num_workers)
        chunks = [new_links[i:i + chunk_size] for i in range(0, len(new_links), chunk_size)]
        
        print(f"Starting parallel scraping with {num_workers} workers on {len(chunks)} chunks...")
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=num_workers) as executor:
            future_to_chunk = {executor.submit(self._process_chunk, chunk): chunk for chunk in chunks}
            
            for future in tqdm(concurrent.futures.as_completed(future_to_chunk), total=len(chunks), desc="Processing Chunks"):
                try:
                    chunk_results = future.result()
                    dados_finais.extend(chunk_results)
                except Exception as exc:
                    print(f"Chunk processing generated an exception: {exc}")
        
        return dados_finais
