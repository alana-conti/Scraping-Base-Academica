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
    def __init__(self, existing_urls=None):
        super().__init__()
        self.university_name = "FURB"
        self.base_url = "https://bu.furb.br/consulta/portalConsulta/"
        self.existing_urls = existing_urls or set()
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

        while pagina_atual <= 6:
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

            # Mapeamento exato para o modelo
            dados_obra = {
                'tipo_documento': tipo_documento,
                'autor': None,
                'titulo': None,
                'orientador': None,
                'assuntos': [],
                'autores_secundarios': [],
                'link_pdf': None,
                'fonte_url': url_detalhe,
                'ano': None,
                'caminho_local': None,
                'resumo_llm': None
            }

            info_table = soup.find('table', class_='info_obra')
            if info_table:
                for row in info_table.find_all('tr'):
                    header = row.find('th').get_text(strip=True) if row.find('th') else ''
                    data_cell = row.find('td')
                    if not data_cell: continue
                    value = data_cell.get_text(strip=True)

                    if header == 'Autor': dados_obra['autor'] = value
                    elif header == 'Título': dados_obra['titulo'] = value
                    elif header == 'Imprenta':
                         import re
                         match = re.search(r'\d{4}', value)
                         if match:
                             dados_obra['ano'] = int(match.group(0))
                    elif header == 'Notas':
                        if 'Orientador' in value:
                            dados_obra['orientador'] = value.replace('Orientador:', '').strip()
                    elif header == 'Assunto': dados_obra['assuntos'].append(value)
                    elif header == 'Autor Secundário': dados_obra['autores_secundarios'].append(value)

            dados_obra['assuntos'] = ', '.join(dados_obra['assuntos'])
            dados_obra['autores_secundarios'] = ', '.join(dados_obra['autores_secundarios'])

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

    def run(self):
        TERMO_DE_BUSCA = 'desenvolvimento regional'
        TIPOS_A_BUSCAR = {
            'DS': 'Dissertação',
            'TE': 'Tese'
        }

        driver = self._setup_driver()
        dados_finais = []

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
            new_links = [l for l in unique_links if l[0] not in self.existing_urls]
                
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
