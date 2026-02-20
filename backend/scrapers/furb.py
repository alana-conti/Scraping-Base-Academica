import time
import math
import concurrent.futures
import pandas as pd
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

import time
import os
import requests
import google.generativeai as genai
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
        self.ppg_name = "Programa de Pós Graduação em Desenvolvimento Regional"
        self.base_url = "https://bu.furb.br/consulta/portalConsulta/"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)
            
        # Configure Gemini API
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel('gemini-pro')
        else:
            self.model = None

    def _setup_driver(self):
        chrome_options = webdriver.ChromeOptions()
        # chrome_options.add_argument('--headless') 
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=chrome_options)
    
    def download_pdf(self, url, title):
        if not url: return None
        try:
            filename = f"{self.clean_filename(title)}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
            if os.path.exists(filepath):
                return filepath
                
            response = requests.get(url, stream=True, verify=False) # SSL verify false for some internal academic sites
            if response.status_code == 200:
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                return filepath
            return None
        except Exception as e:
            print(f"Error downloading PDF {url}: {e}")
            return None

    def clean_filename(self, filename):
        return "".join([c for c in filename if c.isalpha() or c.isdigit() or c==' ']).rstrip().replace(" ", "_")

    def generate_summary(self, pdf_path):
        if not self.model or not pdf_path: return "LLM Summary Unavailable (No Key or PDF)"
        
        # Here we would use a library to read PDF text, then send to Gemini
        # For now, we'll placeholder this or implement basic PDF text extraction if 'pdfplumber' is installed
        try:
            import pdfplumber
            text = ""
            with pdfplumber.open(pdf_path) as pdf:
                # Extract first 5 pages max to save tokens/time
                for page in pdf.pages[:5]:
                    text += page.extract_text() or ""
            
            if not text: return "Could not extract text from PDF."

            prompt = f"Please summarize the following academic paper abstract and main findings in Portuguese: {text[:10000]}"
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as e:
            print(f"Error generating summary: {e}")
            return f"Error gathering summary: {str(e)}"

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
            wait = WebDriverWait(driver, 10)
            wait.until(EC.presence_of_element_located((By.CLASS_NAME, 'info_obra')))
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
                'fonte_url': url_detalhe,
                'ano': None,
                'caminho_local': None,
                'resumo_llm': None,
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
                        import re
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
                        # Clean Title: Remove [recurso eletrônico] and everything after /
                        import re
                        clean_title = value.replace('[recurso eletrônico]', '').strip()
                        # Normalize colon spacing: "Word : Description" -> "Word: Description"
                        clean_title = re.sub(r'\s*:\s*', ': ', clean_title)
                        
                        if '/' in clean_title:
                            clean_title = clean_title.split('/')[0]
                        dados_obra['titulo'] = clean_title.strip()
                        
                        # Fallback for Year: Look for any 4-digit pattern after the slash '/'
                        if not dados_obra.get('ano'):
                             try:
                                 import re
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
                         import re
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
                import time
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
                
                # Generate Summary (if key exists)
                if local_path and self.model:
                     print("Gerando resumo com LLM...")
                     dados_obra['resumo_llm'] = self.generate_summary(local_path)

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

    def run(self, existing_urls=None):
        TERMO_DE_BUSCA = 'desenvolvimento regional'
        TIPOS_A_BUSCAR = {
            'DS': 'Dissertação',
            'TE': 'Tese'
        }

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
            
    
            # Filter out existing URLs
            new_links = [l for l in unique_links if l[0] not in existing_urls]
                
        finally:
            # Close the initial driver used for searching
            driver.quit()

        print(f"\nTotal encontrado: {len(unique_links)}. Já existentes: {len(unique_links) - len(new_links)}. Novos para processar: {len(new_links)}")
        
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
