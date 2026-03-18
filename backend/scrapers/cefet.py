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
from selenium.webdriver.support.ui import Select
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from .base import BaseScraper

class CefetScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "CEFET-RJ"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional e Sistemas Produtivos"  # Matches PPG ID 25 in database
        self.base_url = "https://biblioteca.cefet-rj.br"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    def _setup_driver(self):
        chrome_options = webdriver.ChromeOptions()
        # chrome_options.add_argument('--headless') # Uncomment for headless execution later
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=chrome_options)
    
    def download_pdf(self, url, title):
        if not url: return None
        max_retries = 5
        for attempt in range(max_retries):
            try:
                # Clean title for filename
                filename = "".join([c for c in title if c.isalpha() or c.isdigit() or c==' ']).rstrip().replace(" ", "_")
                filename = f"{filename[:150]}.pdf" # truncate to avoid OS path length limits
                filepath = os.path.join(self.download_dir, filename)
                
                if os.path.exists(filepath):
                    return filepath
                    
                # Aumentado o timeout para 180 segundos conforme lógica FURB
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
                time.sleep(5) # Aumentado para 5 segundos entre tentativas conforme FURB
        return None

    def extract_from_pdf(self, pdf_path):
        """
        Extrai Resumo e Palavras-Chave do PDF (páginas 4-15) usando lógica FURB.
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

            # Lógica FURB de extração (refinada para CEFET-RJ):
            # Boundary 1: RESUMO (start) to Palavras-Chave or Keywords (end)
            # Usando uma regex mais flexível para as âncoras
            resumo_match = re.search(r"(?:RESUMO|Resumo)\s*(.*?)\s*(?:Palavras[- ]?Chave|Keywords|Palabras[- ]?clave|ABSTRACT)", text, re.IGNORECASE | re.DOTALL)
            if resumo_match:
                resumo = resumo_match.group(1).strip()
                
                # Regra de Limpeza FURB adaptada:
                if resumo.startswith('....') or 'RESUMO' in resumo.upper():
                    if 'RESUMO' in resumo.upper():
                        # Divide pela última ocorrência da palavra resumo (caso ela tenha sido capturada no grupo)
                        parts = re.split(r'RESUMO', resumo, flags=re.IGNORECASE)
                        resumo = parts[-1].strip()
                    resumo = re.sub(r'^[\.\s]+', '', resumo)
            
            # Boundary 2: Palavras-Chave (start) to the first "." or next section
            kw_match = re.search(r"(?:Palavras[- ]?Chave|Keywords)[:s]*\s*([^.]*)", text, re.IGNORECASE | re.DOTALL)
            if kw_match:
                palavras_chave = kw_match.group(1).strip()

            return resumo, palavras_chave

        except Exception as e:
            print(f"Erro ao extrair dados do PDF {pdf_path}: {e}")
            return None, None

    def realizar_busca_e_extrair(self, driver, existing_urls=None):
        """
        Navega até a home, abre a busca combinada, preenche o formulário
        e realiza o ciclo: Clique -> Extração -> Voltar para cada item.
        """
        print("\n--- Acessando portal CEFET-RJ e preenchendo formulário ---")
        driver.get(f"{self.base_url}/index.html")
        wait = WebDriverWait(driver, 20)
        dados_finais = []
        existing_urls = existing_urls or set()

        try:
            # Alternar para o frame principal
            wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "mainFrame")))
        except Exception as e:
            print("Erro crítico: Falha ao trocar para o frame mainFrame:", e)
            return []

        try:
            # Ir para Busca combinada
            busca_combinada_tab = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a#lk_comb")))
            busca_combinada_tab.click()
            time.sleep(2)
        except Exception as e:
            print("Aviso: Não foi possível clicar na aba Busca Combinada:", e)
            
        try:
            # Selecionar unidade: Biblioteca campus Nova Iguaçu (valor 4)
            driver.execute_script("$('#geral_bib').val(['4']).multiselect('refresh').trigger('change');")
        except Exception as e:
            print("Aviso: Erro ao preencher Unidade via JS:", e)

        try:
            # Preencher ano: 2018 a 2026
            ano_inicial = driver.find_element(By.CSS_SELECTOR, "input[name='comb_ano1']")
            ano_inicial.clear()
            ano_inicial.send_keys("2018")
            
            ano_final = driver.find_element(By.CSS_SELECTOR, "input[name='comb_ano2']")
            ano_final.clear()
            ano_final.send_keys("2026")
        except Exception as e:
            print("Erro ao preencher campos de ano:", e)

        try:
            # Selecionar Material: Dissertação CEFET/RJ (valor 29)
            driver.execute_script("$('#comb_material').val(['29']).multiselect('refresh').trigger('change');")
        except Exception as e:
            print("Erro ao selecionar o tipo de material via JS:", e)

        try:
            # Clicar no botão Buscar
            btn_buscar = driver.find_element(By.CSS_SELECTOR, "input[name='bt_comb']")
            btn_buscar.click()
        except Exception as e:
            print("Erro ao tentar clicar no botão buscar:", e)
            
        # Esperar resultados carregarem
        time.sleep(5)

        pagina_atual = 1
        total_coletado = 0

        while True:
            # Garantir que estamos no mainFrame
            driver.switch_to.default_content()
            try:
                wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "mainFrame")))
            except:
                pass

            # Esperar pelas tabelas de resultados
            try:
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'table.td_grid_ficha_background')))
                time.sleep(2) 
            except TimeoutException:
                print(f"Fim dos resultados ou time out na página {pagina_atual}.")
                break

            result_tables = driver.find_elements(By.CSS_SELECTOR, 'table.td_grid_ficha_background')
            num_registros = len(result_tables)
            print(f"\nEncontrados {num_registros} registros na página {pagina_atual}.")

            for i in range(num_registros):
                try:
                    # Re-localizar tabelas para evitar StaleElementException
                    driver.switch_to.default_content()
                    wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "mainFrame")))
                    tables = driver.find_elements(By.CSS_SELECTOR, 'table.td_grid_ficha_background')
                    if i >= len(tables): break
                    
                    table = tables[i]
                    
                    # --- NOVO: Coletar Título na listagem para De-duplicação ---
                    # Selector identificado pelo subagent: td.td_ficha_dir (contém o título completo)
                    titulo_ext = None
                    try:
                        titulo_td = table.find_element(By.CSS_SELECTOR, "td.td_ficha_dir")
                        titulo_ext = titulo_td.text.strip().replace('\n', ' ').lower()
                        # Normalizar (remover ':' duplicados ou espaços extras)
                        titulo_ext = re.sub(r'\s*:\s*', ': ', titulo_ext)
                    except:
                        pass

                    if titulo_ext and existing_urls and titulo_ext in existing_urls:
                        print(f"  [.] Registro {i+1}: '{titulo_ext[:50]}...' já processado. Pulando.")
                        continue

                    # --- Coletar data da publicação na listagem (fallback se detalhes falhar) ---
                    ano_ext = None
                    try:
                        texto_tabela = table.text
                        match_ano = re.search(r'(?:Imprenta|Ano|Data).*?(\d{4})', texto_tabela, re.IGNORECASE)
                        if match_ano:
                            ano_ext = int(match_ano.group(1))
                    except:
                        pass
                    
                    # 2. Localizar link 'Detalhes'
                    detalhe_elt = None
                    try:
                        # Prioridade para o seletor fornecido pelo usuário
                        detalhe_elt = table.find_element(By.CSS_SELECTOR, "a[title='Abrir detalhes...']")
                    except:
                        try:
                            # Tenta pelo link que contém "Detalhes" no texto ou classe link_serv
                            links = table.find_elements(By.TAG_NAME, 'a')
                            for l in links:
                                if "detalhes" in l.text.lower() or "detalhes" in (l.get_attribute('onclick') or "").lower():
                                    detalhe_elt = l
                                    break
                            
                            if not detalhe_elt:
                               detalhe_elt = table.find_element(By.CSS_SELECTOR, 'a.link_custom_negrito, a.link_serv')
                        except:
                            pass
                    
                    if not detalhe_elt:
                        print(f"  [-] Registro {i+1}: Link de detalhes não encontrado.")
                        continue

                    if titulo_ext and existing_urls and titulo_ext in existing_urls:
                        print(f"  [.] Registro {i+1}: '{titulo_ext[:50]}...' já processado. Pulando.")
                        continue

                    # Clicar
                    driver.execute_script("arguments[0].scrollIntoView();", detalhe_elt)
                    time.sleep(0.5)
                    detalhe_elt.click()
                    
                    # 3. Extrair detalhes na página de Detalhes
                    dados = self.extrair_detalhes(driver, url_detalhe=None, ano_inicial_extraido=ano_ext, direto=False)
                    
                    if dados:
                        # O título dos detalhes pode ser mais preciso, mas usamos o da lista para o 'skip'
                        final_title = dados.get('titulo') or titulo_ext
                        final_title_norm = final_title.strip().lower()
                        if final_title_norm and existing_urls and final_title_norm in existing_urls:
                             print(f"  [.] Já processado (Título): {final_title[:60]}...")
                             continue
                        
                        dados_finais.append(dados)
                        if final_title: existing_urls.add(final_title.strip().lower())
                        total_coletado += 1
                        suffix = "(com PDF)" if dados.get('link_pdf') else "(sem PDF)"
                        print(f"  [+] Coletado {suffix}: {final_title[:60]}... (Ano: {dados['ano']})")
                    
                    # 4. Voltar para a lista usando o botão 'voltar' da aba/menu lateral
                    try:
                        driver.switch_to.default_content()
                        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "mainFrame")))
                        # O seletor a.link_serv que contém 'voltar' ou chama volta_resultado
                        voltar_btn = wait.until(EC.element_to_be_clickable((By.XPATH, "//a[contains(@class, 'link_serv') and (contains(translate(., 'VOLTAR', 'voltar'), 'voltar') or contains(@href, 'volta_resultado'))]")))
                        voltar_btn.click()
                    except:
                        driver.back()
                    
                    time.sleep(2)
                    
                except Exception as e:
                    print(f"  [!] Erro no registro {i+1}: {e}")
                    try: driver.back()
                    except: pass
                    time.sleep(2)

            # Próxima página - Melhorado para percorrer todas
            # Próxima página - Usando seletores identificados (link_pag)
            try:
                driver.switch_to.default_content()
                wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "mainFrame")))
                
                proximo_valor = pagina_atual + 1
                selector_next = f'a.link_pag[title="Página {proximo_valor}"], a.link_pag[title="Próxima"], span[title="Próxima"], a#lk_proxima'
                next_btns = driver.find_elements(By.CSS_SELECTOR, selector_next)
                
                if next_btns:
                    driver.execute_script("arguments[0].click();", next_btns[0])
                    pagina_atual += 1
                    print(f"\nMovendo para página {pagina_atual}...")
                    time.sleep(5)
                else:
                    print("Fim da paginação (não há mais botões para a próxima página).")
                    break
            except Exception as e:
                print(f"Erro ao tentar mudar de página: {e}")
                break

        return dados_finais

    def extrair_detalhes(self, driver, url_detalhe=None, ano_inicial_extraido=None, direto=True):
        wait = WebDriverWait(driver, 10)
        
        try:
            if direto and url_detalhe:
                driver.switch_to.default_content()
                print(f"\nNavegando diretamente para: {url_detalhe}")
                driver.get(url_detalhe)
            
            # Garantir que estamos no mainFrame (onde SophiA mostra os detalhes)
            driver.switch_to.default_content()
            try:
                wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "mainFrame")))
            except:
                pass

            # Esperar carregar algum elemento de detalhe
            try:
                wait.until(EC.presence_of_element_located((By.CLASS_NAME, 'td_detalhe_descricao')))
            except TimeoutException:
                if "td_detalhe_descricao" not in driver.page_source:
                    print("Aviso: Elementos de detalhe ('td_detalhe_descricao') não localizados.")
                    return None

            soup = BeautifulSoup(driver.page_source, 'html.parser')
            
            # Formar a URL final pra log/banco
            final_url = url_detalhe or driver.current_url
            
            # MFN fix se estiver escondida na pagina atual "modo_busca=..."
            match_mfn = re.search(r'codigo_obra=(\d+)', final_url)
            if match_mfn:
                final_url = f"{self.base_url}/index.php?codigo_obra={match_mfn.group(1)}&content=detalhes&Servidor=1"

            dados_obra = {
                'tipo_documento': 'Dissertação',
                'autor': None,
                'titulo': None,
                'orientador': None,
                'coorientador': 'N/A',
                'assuntos': [],
                'autores_secundarios': "",
                'link_pdf': None,
                'palavras_chave': None,
                'fonte_url': final_url,
                'ano': ano_inicial_extraido,
                'caminho_local': None,
                'resumo': None,
                'referencia': None
            }

            def formatar_nome_sophia(nome_bruto):
                """
                Formata nomes do padrão Sophia: 'Sobrenome, Nome' ou 'I.Sobrenome, Nome'
                para 'Nome Sobrenome'. Lida com múltiplos nomes separados por numeração romana.
                """
                if not nome_bruto: return None
                
                # Remove numeração romana e pontos iniciais (ex: I., II.)
                # E divide se houver múltiplos (separados por algarismos romanos seguidos de ponto)
                partes_brutas = re.split(r'\s*[IVXLCDM]+\.\s*', nome_bruto)
                partes_formatadas = []
                
                for p in partes_brutas:
                    p = p.strip()
                    if not p: continue
                    
                    # Se tiver parênteses com nome completo: 'Andrade, S. R. (Sandro dos Reis)'
                    match_completo = re.search(r'\((.*?)\)', p)
                    if match_completo:
                        nome_limpo = match_completo.group(1).strip()
                        # Pega o sobrenome que vem antes da primeira vírgula
                        sobrenome = p.split(',')[0].strip()
                        partes_formatadas.append(f"{nome_limpo} {sobrenome}")
                        continue

                    if ',' in p:
                        parts = [x.strip() for x in p.split(',')]
                        if len(parts) >= 2:
                            # Inverte: 'Motta, Wladmir Henriques' -> 'Wladmir Henriques Motta'
                            partes_formatadas.append(f"{parts[1]} {parts[0]}")
                        else:
                            partes_formatadas.append(p)
                    else:
                        partes_formatadas.append(p)
                
                return '; '.join(partes_formatadas)

            # --- Extração por Rótulos (td_detalhe_descricao / td_detalhe_descricao_recuo) ---
            labels = soup.find_all('td', class_=re.compile(r'td_detalhe_descricao'))
            for label_td in labels:
                label_text = label_td.get_text(strip=True).replace(':', '')
                value_td = label_td.find_next_sibling('td')
                if not value_td: continue
                value = value_td.get_text(strip=True)

                if label_text == 'Ent. princ.':  # Autor
                    dados_obra['autor'] = formatar_nome_sophia(value)

                elif label_text == 'Título':
                    clean_title = value.replace('[recurso eletrônico]', '').strip()
                    clean_title = re.sub(r'\s*:\s*', ': ', clean_title)
                    if '/' in clean_title:
                        clean_title = clean_title.rsplit('/', 1)[0].strip()
                    dados_obra['titulo'] = clean_title
                    
                    if not dados_obra.get('ano'):
                            year_match = re.search(r"\/.*?(\d{4})", value)
                            if year_match:
                                dados_obra['ano'] = int(year_match.group(1))

                elif label_text == 'Ano':
                        match = re.search(r'\d{4}', value)
                        if match:
                            dados_obra['ano'] = int(match.group(0))
                            
                elif label_text == 'Ent. sec.': # Pode ser Orientador
                    if '(Orient.)' in value:
                        val_limpo = value.replace('(Orient.)', '').strip()
                        dados_obra['orientador'] = formatar_nome_sophia(val_limpo)

                elif label_text == 'Assuntos':
                    assuntos_list = []
                    autlinks = value_td.find_all('table', class_='autLink')
                    if autlinks:
                        for al in autlinks:
                            assuntos_list.append(al.get_text(strip=True))
                    else:
                        assuntos_list.append(value)
                    dados_obra['assuntos'].extend(assuntos_list)

                elif label_text == 'Gerais': # Frequentemente contém o orientador nas notas
                    if 'Orientadores:' in value:
                        match_orient = re.search(r'Orientadores:\s*([^.]+)', value)
                        if match_orient:
                            val_limpo = match_orient.group(1).strip()
                            dados_obra['orientador'] = formatar_nome_sophia(val_limpo)

                elif 'Site' in label_text: # Links para PDF
                    a_link = value_td.find('a')
                    if a_link and a_link.has_attr('href'):
                        href = a_link['href']
                        if label_text == 'Site 1':
                            # Se é Site 1, pegamos independente do nome (pode ser link externo/sharepoint)
                            dados_obra['link_pdf'] = href
                        elif not dados_obra['link_pdf']:
                            # Para outros Sites, verificamos se parece um PDF ou link de download
                            if any(x in href.lower() for x in ['.pdf', 'download', 'sophia', 'sharepoint', 'my.sharepoint']):
                                dados_obra['link_pdf'] = href

            dados_obra['assuntos'] = '; '.join(list(set(dados_obra['assuntos']))) if isinstance(dados_obra['assuntos'], list) else dados_obra['assuntos']

            # --- Extrair Referência ---
            try:
                tabs = driver.find_elements(By.XPATH, "//a[contains(translate(text(), 'REFERNCIA', 'referncia'), 'referncia') or contains(text(), 'Gerais')]")
                if tabs:
                    tabs[0].click()
                    time.sleep(1)
                    ref_containers = driver.find_elements(By.XPATH, "//*[contains(text(), 'Disponível em:') or contains(translate(text(), 'REFERNCIA', 'referncia'), 'referncia')]")
                    if ref_containers:
                         best_candidate = min([c for c in ref_containers if len(c.text) > 10], key=lambda e: len(e.text), default=None)
                         if best_candidate:
                              text_source = best_candidate.text
                              if "Disponível em:" in text_source:
                                  citation_text = text_source.split("Disponível em:")[0].strip()
                              else:
                                  citation_text = text_source
                              citation_text = re.sub(r'Referência|Gerais', '', citation_text, count=1, flags=re.IGNORECASE).strip()
                              dados_obra['referencia'] = citation_text
            except Exception as e:
                pass

            if not dados_obra.get('referencia') and dados_obra['autor'] and dados_obra['titulo'] and dados_obra['ano']:
                 try:
                    surname = dados_obra['autor'].split()[-1].upper()
                    name = " ".join(dados_obra['autor'].split()[:-1])
                    dados_obra['referencia'] = f"{surname}, {name}. {dados_obra['titulo']}. {dados_obra['ano']}."
                 except:
                    pass

            # --- Extrair PDF ---
            try:
                # Se não encontramos link_pdf via etiquetas (Site 1/2), tentamos busca genérica
                if not dados_obra.get('link_pdf'):
                    pdf_elements = driver.find_elements(By.XPATH, "//a[contains(text(), 'Site') or contains(text(), 'Conteúdo') or contains(@href, '.pdf')]")
                    pdf_link = None
                    for el in pdf_elements:
                        href = el.get_attribute('href')
                        if href and ('.pdf' in href.lower() or 'download' in href.lower() or 'sharepoint' in href.lower()):
                            pdf_link = href
                            break
                    
                    if not pdf_link:
                         pdf_tag = soup.select_one('table.exemplar a[href*=".pdf"]')
                         if pdf_tag:
                              pdf_link = pdf_tag.get('href')
                    
                    if pdf_link:
                        if not pdf_link.startswith('http'):
                            pdf_link = f"{self.base_url}/{pdf_link.lstrip('/')}"
                        dados_obra['link_pdf'] = pdf_link

                # Se temos um link de PDF (seja via label ou busca), tentamos o download e extração
                if dados_obra.get('link_pdf'):
                    pdf_url = dados_obra['link_pdf']
                    print(f"Baixando PDF: {dados_obra['titulo'][:60]}...")
                    local_path = self.download_pdf(pdf_url, dados_obra['titulo'] or "cefet_document")
                    dados_obra['caminho_local'] = local_path
                    
                    if local_path:
                        print(f"Extraindo Resumo e Palavras-Chave do PDF...")
                        resumo, kws = self.extract_from_pdf(local_path)
                        dados_obra['resumo'] = resumo
                        dados_obra['palavras_chave'] = kws
            except Exception as e:
                print("Erro ao tentar baixar/extrair PDF:", e)

            return dados_obra
        except Exception as e:
            print(f"Erro ao processar o link de detalhes: {e}")
            return None


    def run(self, existing_urls=None, force_update=False):
        self.force_update = force_update
        driver = self._setup_driver()
        dados_finais = []
        
        urls_to_skip = set() if force_update else (existing_urls or set())

        try:
            dados_finais = self.realizar_busca_e_extrair(driver, existing_urls=urls_to_skip)
        finally:
            driver.quit()

        return dados_finais

if __name__ == "__main__":
    scraper = CefetScraper()
    # For testing, we can pass an empty set to force processing the first results
    results = scraper.run(existing_urls=set())
    print(f"\nColetados {len(results)} registros.")
    for res in results[:3]:
        print(f"Título: {res['titulo']}")
        print(f"Resumo: {res['resumo'][:100]}..." if res['resumo'] else "Resumo: N/A")
        print(f"Palavras-chave: {res['palavras_chave']}")
        print("-" * 30)
