import os
import re
import time
import requests
import urllib3
import unicodedata
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from .base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UFRJScraper(BaseScraper):
    def __init__(self, headless: bool = True):
        super().__init__()
        self.university_name = "UFRJ"
        self.ppg_name = "Programa de Pós-graduação em Planejamento Urbano e Regional"
        self.base_url = "https://minerva.ufrj.br/F"
        self.headless = headless
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    def _get_driver(self):
        chrome_options = Options()
        if self.headless:
            chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--log-level=3")
        
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.set_page_load_timeout(60)
        return driver

    def _normalize(self, text: str) -> str:
        """Normaliza texto para facilitar comparação (remove acentos e espaços)."""
        if not text: return ""
        text = unicodedata.normalize('NFD', text).encode('ascii', 'ignore').decode('utf-8')
        return text.lower().strip()

    def _resolve_pdf_link(self, driver, initial_url: str) -> Optional[str]:
        """Navega pelo verificador do Minerva para pegar o link real do PDF."""
        if not initial_url or "minerva.ufrj.br" not in initial_url and ".pdf" in initial_url.lower():
            return initial_url
            
        main_window = driver.current_window_handle
        try:
            # 1. Abrir o link de acesso eletrônico (pode ser numa nova aba)
            driver.execute_script(f"window.open('{initial_url}', '_blank');")
            time.sleep(2)
            
            # Mudar para a nova aba
            for handle in driver.window_handles:
                if handle != main_window:
                    driver.switch_to.window(handle)
                    break
            
            # 2. Procurar o ícone de acesso. Geralmente é uma imagem dentro de um link 
            # ao lado de 'Clique no ícone para acesso:'
            try:
                # Tenta localizar o ícone. O Minerva costuma usar um link com uma imagem de folha ou similar.
                # Procuramos por um link que não seja o de 'Voltar' ou 'Ajuda'
                wait = WebDriverWait(driver, 10)
                icon_link = wait.until(EC.element_to_be_clickable((By.XPATH, "//a[img and not(contains(@href, 'javascript'))]")))
                icon_link.click()
                time.sleep(3)
                
                # 3. Capturar a URL final
                final_url = driver.current_url
                
                # Se ainda estiver no domínio minerva e não for PDF, talvez precise de mais um clique ou falhou
                if ".pdf" in final_url.lower() or "pantheon" in final_url.lower():
                    return final_url
                return final_url
            except:
                # Se falhar o verificador, retorna o inicial
                return initial_url
        finally:
            # Fechar abas extras e voltar para a principal
            for handle in driver.window_handles:
                if handle != main_window:
                    driver.switch_to.window(handle)
                    driver.close()
            driver.switch_to.window(main_window)

    def _generate_abnt_reference(self, item_data: Dict[str, Any]) -> str:
        """Gera uma referência ABNT aproximada com base nos dados disponíveis."""
        try:
            # Preparar o Autor (Invertendo de volta ou usando original)
            author = item_data.get("autor", "")
            if author:
                # Tenta pegar Último Sobrenome em CAIXA ALTA
                parts = author.split()
                if len(parts) > 1:
                    surname = parts[-1].upper()
                    first_names = " ".join(parts[:-1])
                    author_cite = f"{surname}, {first_names}"
                else:
                    author_cite = author.upper()
            else:
                author_cite = "AUTOR DESCONHECIDO"

            title = item_data.get("titulo", "Título não disponível")
            ano = item_data.get("ano", "s.d.")
            tipo = "Dissertação (Mestrado)" if "Dissertação" in str(item_data.get("tipo_documento", "")) else "Tese (Doutorado)"
            
            ref = (f"{author_cite}. {title}. {ano}. {tipo} - "
                   f"Instituto de Pesquisa e Planejamento Urbano e Regional, "
                   f"Universidade Federal do Rio de Janeiro, Rio de Janeiro, {ano}.")
            return ref
        except:
            return "Referência não gerada"

    def _format_author_name(self, name: str) -> str:
        """Converte 'SOBRENOME, Nome' para 'Nome Sobrenome' e remove pontos internos."""
        if not name: return ""
        
        # Inversão se houver vírgula
        if ',' in name:
            parts = [p.strip() for p in name.split(',')]
            if len(parts) >= 2:
                surname = parts[0]
                first_names = " ".join(parts[1:])
                name = f"{first_names} {surname}"
        
        # Remoção de pontos e normalização de espaços
        name = name.replace('.', ' ')
        name = re.sub(r'\s+', ' ', name).strip()
        return name

    def _clean_orientador(self, name: str) -> str:
        """Remove termos como 'Orientador:', 'Orientadora:', pontos e normaliza espaços."""
        if not name: return name
        prefixes = [
            r"orientador[a]?[:\s]*", 
            r"orient\.", 
            r"prof\.[a]?[\s]*",
            r"dr\.[a]?[\s]*"
        ]
        cleaned = name
        for pattern in prefixes:
            cleaned = re.sub(pattern, "", cleaned, flags=re.I).strip()
        
        # Remover pontos e espaços extras
        cleaned = cleaned.replace('.', ' ')
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        return cleaned

    def _parse_record_page(self, html: str, source_url: str) -> Dict[str, Any]:
        soup = BeautifulSoup(html, "html.parser")
        dados = {
            "tipo_documento": None,
            "autor": None,
            "titulo": None,
            "orientador": None,
            "coorientador": "N/A",
            "assuntos": [],
            "autores_secundarios": "",
            "link_pdf": None,
            "palavras_chave": None,
            "fonte_url": source_url,
            "ano": None,
            "caminho_local": None,
            "resumo": None,
            "referencia": None,
        }

        rows = soup.find_all("tr")
        subjects = []
        author_sec = []

        for row in rows:
            label_td = row.find("td", id="bold")
            value_td = row.find("td", align="left", class_="td1")
            if not label_td or not value_td:
                continue
            
            label = self._normalize(label_td.get_text())
            value = value_td.get_text(" ", strip=True)

            if "material" in label:
                dados["tipo_documento"] = value
            elif "autor principal" in label:
                dados["autor"] = self._format_author_name(value)
            elif "titulo" in label:
                # Remove o sufixo de autor "/ Autor Name" e o símbolo '/'
                title_clean = value.split(' / ')[0].strip()
                dados["titulo"] = title_clean.rstrip('/').strip().rstrip('.')
            elif "imprenta" in label:
                match = re.search(r"\d{4}", value)
                if match:
                    dados["ano"] = int(match.group(0))
            elif "nota geral" in label:
                if "orientador" in value.lower():
                    raw_orient = value.split(':')[-1].strip() if ':' in value else value
                    dados["orientador"] = self._clean_orientador(raw_orient)
                elif "banca" in value.lower():
                    author_sec.append(value)
            elif "resumo" in label:
                if not dados["resumo"]:
                    dados["resumo"] = value
                else:
                    dados["resumo"] += " " + value
            elif "assunto" in label:
                subjects.append(value.rstrip('.'))
            elif "referencia" in label or "citacao" in label:
                dados["referencia"] = value
            elif "autor secundario" in label:
                if "orient." in value.lower() and not dados["orientador"]:
                    dados["orientador"] = self._clean_orientador(value.split(',')[0].strip())
                author_sec.append(value)
            elif "acesso eletronico" in label:
                link_a = value_td.find('a', href=True)
                if link_a:
                    href = link_a['href']
                    if "javascript:open_window" in href:
                        match = re.search(r'"(https?://.*?)"', href)
                        if match: dados["link_pdf"] = match.group(1)
                    else:
                        dados["link_pdf"] = href

        if subjects:
            dados["assuntos"] = "; ".join(subjects)
            dados["palavras_chave"] = dados["assuntos"]
        if author_sec:
            dados["autores_secundarios"] = " | ".join(author_sec)

        # Cleanup Resumo priorizando Português
        if dados["resumo"]:
            pt_match = re.search(r"\[PT\]\s*(.*?)(?=\[EN\]|$)", dados["resumo"], re.S | re.I)
            if pt_match:
                dados["resumo"] = pt_match.group(1).strip()
            else:
                dados["resumo"] = dados["resumo"].replace("[PT]", "").replace("[EN]", "").strip()

        return dados

    def _scrape_type(self, driver, material_label: str, existing_titles: set = None, limit: Optional[int] = None, db=None, ppg_id=None) -> List[Dict[str, Any]]:
        results = []
        if existing_titles is None: existing_titles = set()
        
        # 1. Iniciar sessão e obter ID base
        driver.get(self.base_url)
        time.sleep(2)
        
        try:
            # Capturar a URL da sessão atual para construir a busca direta
            session_id_url = driver.current_url.split('?')[0]
            material_code = "TMFRJ" if "Dissertação" in material_label else "TDFRJ"
            
            # Construir URL de busca completa para contornar falhas no formulário HTML
            search_url = (
                f"{session_id_url}?func=find-d&find_code=WRD&request=Planejamento+Urbano+e+Regional"
                f"&local_base=IPPUR&filter_code_4=WMA&filter_request_4={material_code}"
                f"&adjacent1=N&x=0&y=0"
            )
            
            print(f"[{material_label}] Acessando busca direta filtrada...")
            driver.get(search_url)
            time.sleep(3)
            
            wait = WebDriverWait(driver, 20)
            
            # 2. Na página de resultados, clicar no link Total para ver a lista
            try:
                # O texto "Nº de registros" ou "Total" indica a contagem
                total_link = wait.until(EC.element_to_be_clickable((By.XPATH, "//a[contains(@href, 'func=short-0')]")))
                total_link.click()
            except:
                # Pode já estar na lista de resultados ou ser resultado único
                pass
                
            # 3. Entrar no primeiro registro da lista (#1)
            try:
                first_record = wait.until(EC.element_to_be_clickable((By.XPATH, "//table//tr/td[1]/a[text()='1']")))
                first_record.click()
            except:
                print(f"[{material_label}] Não foi possível encontrar a lista de registros.")
                return []
            
            # 4. Loop de coleta navegando com o ícone "Next Record"
            count = 0
            while True:
                if limit and count >= limit: break
                
                # Garantir que a página de detalhes carregou
                wait.until(EC.presence_of_element_located((By.ID, "bold")))
                
                # Extrair o título primeiro para verificar se já existe
                raw_html = driver.page_source
                soup_peek = BeautifulSoup(raw_html, "html.parser")
                record_title = ""
                # Localizar título (mesma lógica do parse)
                for tr in soup_peek.find_all("tr"):
                    l_td = tr.find("td", id="bold")
                    v_td = tr.find("td", align="left", class_="td1")
                    if l_td and v_td and "titulo" in self._normalize(l_td.get_text()):
                        record_title = v_td.get_text(" ", strip=True).split(' / ')[0].strip().rstrip('/').strip().rstrip('.')
                        break
                
                if record_title and self._normalize(record_title) in existing_titles:
                    print(f"   ↷ Pulando (já existe): {record_title[:50]}...")
                    # Tentar pular para o próximo
                    try:
                        next_btn = driver.find_element(By.XPATH, "//img[contains(@alt, 'Next Record') or contains(@alt, 'Próximo')]/..")
                        next_btn.click()
                        time.sleep(1.5)
                        continue
                    except:
                        break

                # Extrair dados completos
                item_data = self._parse_record_page(raw_html, driver.current_url)
                # Gerar referência ABNT dinamicamente
                item_data["referencia"] = self._generate_abnt_reference(item_data)
                
                if item_data.get("titulo"):
                    # Resolver o link real do PDF se existir acesso eletrônico
                    if item_data["link_pdf"]:
                        print(f"   → Resolvendo verificador de PDF...")
                        real_pdf_url = self._resolve_pdf_link(driver, item_data["link_pdf"])
                        item_data["link_pdf"] = real_pdf_url
                    
                    if item_data["link_pdf"] and not item_data["caminho_local"]:
                        item_data["caminho_local"] = self._download_file_requests(item_data["link_pdf"], item_data["titulo"])
                    
                    results.append(item_data)
                    count += 1
                    print(f"   ✓ {count}: {item_data['titulo'][:60]}...")
                    
                    # Salvar imediatamente no banco se a sessão foi fornecida
                    if db and ppg_id:
                        try:
                            from backend.database import crud
                            crud.create_publication(db, item_data, ppg_id)
                            db.commit()
                            print(f"   💾 Salvo no banco.")
                        except Exception as save_err:
                            print(f"   ⚠️ Erro ao salvar registro: {save_err}")
                            db.rollback()
                
                # Tentar encontrar o ícone de "Próximo Registro" pelo atributo ALT
                try:
                    # O seletor busca por imagens cujo ALT contenha 'Next' ou 'Próximo'
                    next_btn = driver.find_element(By.XPATH, "//img[contains(@alt, 'Next Record') or contains(@alt, 'Próximo')]/..")
                    # Se não tiver o parâmetro set_entry crescente, chegamos ao fim
                    if "entry=" not in next_btn.get_attribute("href"):
                        break
                    
                    next_btn.click()
                    time.sleep(2) # Pausa necessária para o servidor Aleph
                except:
                    # Sem botão "Próximo", fim da lista
                    break
                    
        except Exception as e:
            print(f"Erro durante a coleta de {material_label}: {e}")
            
        return results

    def _download_file_requests(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            resp = requests.get(url, stream=True, timeout=60, verify=False, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            })
            # Se for PDF ou portal Pantheon
            if resp.status_code == 200:
                filename = "".join(c for c in title if c.isalnum() or c == " ")[:80].strip().replace(" ", "_") + ".pdf"
                filepath = os.path.join(self.download_dir, filename)
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                return filepath
        except: pass
        return None

    def run(self, existing_urls=None, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        # O existing_urls no sistema principal costuma ser o conjunto de títulos
        titles_set = set()
        if existing_urls:
            # Normalizar os títulos existentes para comparação segura
            titles_set = {self._normalize(t) for t in existing_urls}

        from backend.database import connection, crud
        db = connection.SessionLocal()
        
        driver = self._get_driver()
        all_results = []
        try:
            # Preparar University e PPG ID para o salvamento imediato
            uni = crud.get_or_create_university(db, name="UFRJ", region="Sudeste")
            ppg = crud.get_or_create_ppg(db, name=self.ppg_name, university_id=uni.id)
            
            print(f"\n--- Iniciando Coleta de Dissertações ---")
            all_results.extend(self._scrape_type(driver, "Dissertação Mestrado UFRJ", existing_titles=titles_set, limit=limit, db=db, ppg_id=ppg.id))
            
            print(f"\n--- Iniciando Coleta de Teses ---")
            all_results.extend(self._scrape_type(driver, "Tese Doutorado UFRJ", existing_titles=titles_set, limit=limit, db=db, ppg_id=ppg.id))
        finally:
            driver.quit()
            db.close()

        return all_results
