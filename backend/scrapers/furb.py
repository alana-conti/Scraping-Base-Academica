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
        chrome_options.add_argument('--headless') 
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=chrome_options)
    
    def download_pdf(self, url, title):
        if not url: return None
        max_retries = 3
        for attempt in range(max_retries):
            try:
                clean_title = "".join([c for c in title if c.isalnum() or c==' ']).rstrip().replace(" ", "_")
                filename = f"{clean_title[:100]}.pdf"
                filepath = os.path.join(self.download_dir, filename)
                
                if os.path.exists(filepath):
                    return filepath
                    
                response = requests.get(url, stream=True, verify=False, timeout=60)
                if response.status_code == 200:
                    with open(filepath, 'wb') as f:
                        f.write(response.content)
                    return filepath
            except Exception as e:
                print(f"Erro ao baixar PDF {url}: {e}")
            time.sleep(2) 
        return None

    def extract_from_pdf(self, pdf_path):
        if not pdf_path or not os.path.exists(pdf_path):
            return None, None
            
        try:
            text = ""
            with pdfplumber.open(pdf_path) as pdf:
                start_page = 3
                end_page = min(len(pdf.pages), 15)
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

    def buscar_links_por_tipo(self, driver, termo_busca, tipo_material_codigo, tipo_material_nome):
        payload = {
            'menu': 'avancada', 'pesqNova': 'S', 'tpConsulta1': '2', 'expBusca1': termo_busca,
            'tpOperador1': 'E', 'tpConsulta2': '0', 'expBusca2': '', 'tpOperador2': 'E',
            'tpConsulta3': '0', 'expBusca3': '', 'cdBibDep': 'ALL',
            'tpMaterial': tipo_material_codigo, 'pesqAcervo': 'T'
        }
        base_url_resultados = "https://bu.furb.br/consulta/portalConsulta/pesqAvancada2.php"
        url_busca = f"{base_url_resultados}?{urlencode(payload)}"

        driver.get(url_busca)

        links_encontrados = []
        pagina_atual = 1
        wait = WebDriverWait(driver, 15)

        while True:
            try:
                wait.until(EC.presence_of_element_located((By.CLASS_NAME, 'result_search')))
                soup = BeautifulSoup(driver.page_source, 'html.parser')
                links_na_pagina = soup.select('div.result_search a[href*="recuperaMfnCompleto.php"]')

                if not links_na_pagina:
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
                    break
                    
            except TimeoutException:
                break

        return links_encontrados

    def extrair_detalhes_da_pagina(self, driver, url_detalhe, tipo_documento):
        try:
            driver.get(url_detalhe)
            wait = WebDriverWait(driver, 20)
            wait.until(EC.presence_of_element_located((By.CLASS_NAME, 'info_obra')))
            time.sleep(2)
            
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            
            normalized_tipo = tipo_documento
            if "Disserta" in tipo_documento:
                normalized_tipo = "Dissertação"
            elif "Tese" in tipo_documento:
                normalized_tipo = "Tese"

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
                'resumo': None,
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
                        raw_author = re.sub(r'[0-9\-\.]', '', value).strip()
                        if ',' in raw_author:
                            parts = raw_author.split(',')
                            if len(parts) >= 2:
                                dados_obra['autor'] = f"{parts[1].strip()} {parts[0].strip()}"
                            else:
                                dados_obra['autor'] = raw_author
                        else:
                            dados_obra['autor'] = raw_author

                    elif header == 'Título': 
                        clean_title = value.replace('[recurso eletrônico]', '').strip()
                        clean_title = re.sub(r'\s*:\s*', ': ', clean_title)
                        if '/' in clean_title:
                            clean_title = clean_title.rsplit('/', 1)[0].strip()
                        dados_obra['titulo'] = clean_title

                    elif header == 'Imprenta':
                         match = re.search(r'\d{4}', value)
                         if match:
                             dados_obra['ano'] = int(match.group(0))
                    elif header == 'Notas':
                        if 'Orientador:' in value or 'Orientadora:' in value:
                            raw_orientador = value.replace('Orientador:', '').replace('Orientadora:', '').strip()
                            if raw_orientador.endswith('.'):
                                raw_orientador = raw_orientador[:-1]
                            dados_obra['orientador'] = raw_orientador.strip()
                        elif 'Coorientador:' in value or 'Coorientadora:' in value:
                            raw_coorientador = value.replace('Coorientador:', '').replace('Coorientadora:', '').strip()
                            if raw_coorientador.endswith('.'):
                                raw_coorientador = raw_coorientador[:-1]
                            dados_obra['coorientador'] = raw_coorientador.strip()

                    elif header == 'Assunto': dados_obra['assuntos'].append(value)
                    elif header == 'Autor Secundário': dados_obra['autores_secundarios'].append(value)

            dados_obra['assuntos'] = ', '.join(dados_obra['assuntos'])
            dados_obra['autores_secundarios'] = ', '.join(dados_obra['autores_secundarios'])
            
            # Reference Fallback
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
                local_path = self.download_pdf(dados_obra['link_pdf'], dados_obra['titulo'])
                dados_obra['caminho_local'] = local_path
                if local_path:
                    resumo, kws = self.extract_from_pdf(local_path)
                    dados_obra['resumo'] = resumo
                    dados_obra['palavras_chave'] = kws

            return dados_obra
        except Exception as e:
            print(f"Erro ao processar {url_detalhe}: {e}")
            return None

    def _process_chunk(self, links):
        driver = self._setup_driver()
        results = []
        try:
            for url, tipo in links:
                dados = self.extrair_detalhes_da_pagina(driver, url, tipo)
                if dados:
                    results.append(dados)
        finally:
            driver.quit()
        return results

    def run(self, existing_urls=None, force_update=False):
        TERMO_DE_BUSCA = 'desenvolvimento regional'
        TIPOS_A_BUSCAR = {'DS': 'Dissertação', 'TE': 'Tese'}
        existing_urls = existing_urls or set()

        driver = self._setup_driver()
        all_links = []
        try:
            for codigo, nome in TIPOS_A_BUSCAR.items():
                links = self.buscar_links_por_tipo(driver, TERMO_DE_BUSCA, codigo, nome)
                all_links.extend(links)
        finally:
            driver.quit()

        print(f"Total links encontrados: {len(all_links)}. Verificando novos títulos...")

        # For speed in Selenium, we visit and check title. 
        # Ideally we could extract title from search results in buscar_links_por_tipo.
        num_workers = 3
        chunk_size = math.ceil(len(all_links) / num_workers) if all_links else 1
        chunks = [all_links[i:i + chunk_size] for i in range(0, len(all_links), chunk_size)]
        
        dados_finais = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=num_workers) as executor:
            future_to_chunk = {executor.submit(self._process_chunk, chunk): chunk for chunk in chunks}
            for future in tqdm(concurrent.futures.as_completed(future_to_chunk), total=len(chunks), desc="Processing"):
                results = future.result()
                for d in results:
                    title_norm = d.get('titulo', '').strip().lower()
                    if title_norm in existing_urls:
                        continue
                    dados_finais.append(d)
        
        return dados_finais
