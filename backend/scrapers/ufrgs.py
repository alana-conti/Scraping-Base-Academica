import re
import json
import time
import io
import requests
import pdfplumber
import urllib3
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

urllib3.disable_warnings()

try:
    from .base import BaseScraper
except ImportError:
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from scrapers.base import BaseScraper

class UfrgsScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UFRGS"
        self.region = "Sul"
        self.ppg_name = "Programa de Pós-graduação em Dinâmicas Regionais e Desenvolvimento"

        self.start_urls = [
            {
                "url": "https://research.ebsco.com/c/5ovcoe/search/results?q=Planejamento+Urbano+e+Regional&autocorrect=n&expanders=fullText&expanders=concept&facetFilter=sourceTypes%3ANTUwRFM%3D&limiters=FT1%3AY&searchMode=all&searchSegment=all-results&sqId=sq%3A0e75797c-2c96-4ef6-bb04-5d585c6a2ede&skipResultsFetch=true",
                "program_name": "Planejamento Urbano e Regional"
            },
            {
                "url": "https://research.ebsco.com/c/5ovcoe/search/results?q=Din%C3%A2micas+Regionais+e+Desenvolvimento&autocorrect=n&expanders=fullText&expanders=concept&facetFilter=sourceTypes%3ANTUwRFM%3D&limiters=FT1%3AY&searchMode=all&searchSegment=all-results&skipResultsFetch=true&sqId=sq%3Aa5796618-114a-46ab-ad60-125b31ef4223",
                "program_name": "Dinâmicas Regionais e Desenvolvimento"
            }
        ]
        
    def _invert_name(self, name: str) -> str:
        """Convert 'Surname, Name' to 'Name Surname'"""
        raw = re.sub(r"[0-9\-\.]", "", name).strip()
        if "," in raw:
            parts = raw.split(",", 1)
            return f"{parts[1].strip()} {parts[0].strip()}"
        return raw

    def _normalize_text(self, text: str) -> str:
        """Remove acentos, transforma em minúsculas e remove espaços duplos."""
        if not text:
            return ""
        import unicodedata
        text = unicodedata.normalize('NFKD', str(text)).encode('ASCII', 'ignore').decode('utf-8')
        return " ".join(text.lower().split())

    def _check_ppg_match(self, expected_ppg: str, text: str) -> bool:
        """Checa se o nome do PPG consta no texto, tolerando formatações e erros de grafia conhecidos."""
        norm_text = self._normalize_text(text)
        expected_norm = self._normalize_text(expected_ppg)
        if expected_norm in norm_text:
            return True
        if "planejamento urbano" in expected_norm:
            # Tolerância para o erro de grafia do repositório
            if self._normalize_text("planejameno urbano e regional") in norm_text:
                 return True
        return False

    def _extract_pdf_keywords(self, text: str) -> Optional[str]:
        """Tenta achar 'Palavras-chave:' ou 'Keywords:' de forma leniente e pega o texto a seguir."""
        match = re.search(r'(?i)(palavras?[\-\s]?chaves?|keywords?)[\s\:\-]+([\s\S]{5,300}?)(\n\s*\n|Abstract|Resumo|Introdução|\Z)', text)
        if match:
            kw = match.group(2).strip()
            kw = re.sub(r'\s+', ' ', kw)
            return kw
        return None

    def _create_driver(self):
        """Inicializa ou reinicializa uma nova instância do Chrome Driver."""
        options = Options()
        options.add_argument("--headless")
        options.add_argument("--lang=pt-BR")
        options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--log-level=3")
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        driver.set_page_load_timeout(60)
        return driver

    def run(self, existing_urls=None, max_pages=None) -> List[Dict[str, Any]]:
        results = []
        try:
            driver = self._create_driver()
        except Exception as e:
            print(f"Erro ao iniciar o Selenium: {e}")
            return []

        for target in self.start_urls:
            print(f"Buscando publicações para o PPG: {target['program_name']}")
            items = self._scrape_search_results(driver, target["url"], target["program_name"], existing_urls or set(), max_pages)
            results.extend(items)
            
        driver.quit()
        return results

    def _scrape_search_results(self, driver, url: str, ppg_raw_name: str, existing_titles: set, max_pages: int = None) -> List[Dict[str, Any]]:
        results = []
        try:
            driver.get(url)
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div[class*='search-result-item']"))
            )
            time.sleep(3) 
        except Exception as e:
            print(f"Erro ao acessar {url}: {e}")
            return results

        detail_links = []
        page_num = 1
        
        while True:
            if max_pages and page_num > max_pages:
                 print(f"  [DEBUG] Limite de {max_pages} páginas de busca alcançado.")
                 break
                 
            print(f"  Explorando os resultados da página {page_num}...")
            soup = BeautifulSoup(driver.page_source, "html.parser")
            items = soup.find_all("div", class_=lambda c: c and "search-result-item" in c)
            
            for item in items:
                title_tag = item.find("h3")
                if not title_tag:
                    continue
                title = ''.join(title_tag.stripped_strings)
                title_norm = self._normalize_text(title)
                existing_normalized = [self._normalize_text(t) for t in existing_titles]
                if title_norm in existing_normalized:
                    continue

                link_tag = item.find("a", href=lambda href: href and "/details/" in href)
                if not link_tag:
                     link_tag = title_tag.find("a") or title_tag.parent if title_tag.parent.name == "a" else None
                    
                if link_tag:
                    detail_href = link_tag.get("href")
                    if detail_href:
                        if not detail_href.startswith("http"):
                            detail_href = "https://research.ebsco.com" + detail_href
                            
                        if not any(detail_href == h for t, h in detail_links):
                            detail_links.append((title, detail_href))
            
            xpath_selectors = [
                 "//button[contains(@class, 'eb-pagination__button')]",
                 "//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'mostrar mais resultados')]",
                 "//button[contains(@aria-label, 'Próxima')]",
                 "//button[contains(@aria-label, 'Next')]",
                 "//button[contains(@data-testid, 'next')]",
                 "//button[contains(text(), 'Carregar mais')]",
                 "//button[contains(text(), 'Load more')]"
            ]
            
            click_success = False
            for xpath in xpath_selectors:
                try:
                    btn = driver.find_element(By.XPATH, xpath)
                    if btn.is_displayed() and btn.is_enabled():
                        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                        time.sleep(1)
                        driver.execute_script("arguments[0].click();", btn)
                        time.sleep(4)
                        page_num += 1
                        click_success = True
                        break
                except Exception:
                    pass
            
            if not click_success:
                 break
                 
        print(f"  Total de links rastreados para inspecionar: {len(detail_links)}")
        
        # Injetar tese obrigatória esquecida pelos filtros da base
        if "planejamento urbano" in self._normalize_text(ppg_raw_name):
            force_url = "https://research.ebsco.com/c/5ovcoe/search/details/iz6wjngsun?limiters=FT1%3AY&skipResultsFetch=true"
            force_title = "Estudo e localização das áreas de inundação em"
            if not any("iz6wjngsun" in h for t, h in detail_links):
                detail_links.insert(0, (force_title, force_url))

        for title, detail_href in detail_links:
            # Blocklist de teses problemáticas/duplicadas relatadas pelo usuário
            ignored_ids = [
                "gislsuccuj", "22xf5dvo7v", "clv2viiudz", "4j2lljaypr",
                "srdjj4hvxj", "ozvgjajlt5", "odw2j6t2rf", "slbdudfcyb",
                "vijixflgnv", "gbj4suouiv", "xurvdccfcz", "bggbcm3js5",
                "pgwdw7ihvf", "ksonca2quv", "4stgnvnhv5", "m2cqubdp5n",
                "kh5vfeuzkj", "5p7ytt3b5b", "nkeowor5vr", "h4ooyzlm2v",
                "333xflrzbn", "4tda2kvbpr"
            ]
            if any(ign_id in detail_href for ign_id in ignored_ids):
                print(f"  [!] Ignorando tese duplicada/bloqueada: {title[:50]}...")
                continue
                
            print(f"  Acessando detalhes: {title[:50]}...")
            retry_count = 0
            while retry_count < 2:
                try:
                    dados = self._extract_details(driver, detail_href, ppg_raw_name, title)
                    if dados:
                        results.append(dados)
                    break # Success!
                except Exception as e:
                    error_msg = str(e).lower()
                    if "retries exceeded" in error_msg or "connection refused" in error_msg or "target machine actively refused" in error_msg or "no such execution context" in error_msg or "disconnected" in error_msg:
                        print("    [!] Navegador travou ou perdeu a conexão. Invocando Fênix (Reiniciando Driver)...")
                        try:
                            driver.quit()
                        except:
                            pass
                        time.sleep(2)
                        driver = self._create_driver()
                        retry_count += 1
                        print("    [!] Driver recriado. Tentando extrair a tese novamente...")
                    else:
                        print(f"    [X] Erro desconhecido ao extrair detalhes: {e}")
                        break

        return results
        
    def _check_external_link(self, url: str, expected_ppg: str) -> tuple[bool, str, Optional[str], Optional[str]]:
        """
        Retorna (is_valid_ppg, final_pdf_url, tipo_documento, palavras_chave).
        Resolve links externos como Lume e lê o texto do Repositorio ou PDF via requests.
        """
        try:
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/119.0.0.0"}
            resp = requests.get(url, headers=headers, timeout=20, verify=False)
            founded_type = None
            
            pdf_kws = None
            
            # 1. Se for um PDF direto
            if "application/pdf" in resp.headers.get("Content-Type", "") or url.lower().endswith(".pdf") or b"%PDF" in resp.content[:10]:
                is_valid = False
                try:
                    with pdfplumber.open(io.BytesIO(resp.content)) as pdf:
                        for i in range(min(15, len(pdf.pages))):
                            text = pdf.pages[i].extract_text()
                            if text:
                                t_lower = text.lower()
                                if self._check_ppg_match(expected_ppg, text):
                                    is_valid = True
                                if not founded_type:
                                    if "disserta" in t_lower or "master" in t_lower or "dissertation" in t_lower:
                                        founded_type = "Dissertação"
                                    elif "tese" in t_lower or "thesis" in t_lower or "theses" in t_lower or "doctoral" in t_lower:
                                        founded_type = "Tese"
                                        
                                if not pdf_kws:
                                    pdf_kws = self._extract_pdf_keywords(text)
                                        
                                if is_valid and founded_type and pdf_kws:
                                    break
                except Exception as e:
                    print(f"      [DEBUG] Erro lendo PDF direto com pdfplumber: {e}")
                return is_valid, url, founded_type, pdf_kws

            # 2. Se for uma página HTML (Ex: Repositório DSpace Lume)
            soup = BeautifulSoup(resp.content, "html.parser")
            page_text = soup.get_text(" ", strip=True)
            
            is_valid = self._check_ppg_match(expected_ppg, page_text)
            
            # Tenta achar o Tipo da tese
            for tag in soup.find_all(["dt", "td", "span", "strong", "div"]):
                tag_text = tag.get_text(strip=True).lower()
                if tag_text in ["tipo", "tipo:", "type", "type:", "tipo de documento", "document type"]:
                    next_tag = tag.find_next_sibling() or tag.find_next(["dd", "td", "span", "div"])
                    if next_tag:
                        val = next_tag.get_text(strip=True).lower()
                        if "disserta" in val or "master" in val or "dissertation" in val:
                            founded_type = "Dissertação"
                            break
                        elif "tese" in val or "thesis" in val or "theses" in val or "doctoral" in val:
                            founded_type = "Tese"
                            break
            if not founded_type:
                if "disserta" in page_text or "dissertation" in page_text:
                    founded_type = "Dissertação"
                elif "tese" in page_text or "thesis" in page_text or "theses" in page_text:
                    founded_type = "Tese"
            
            final_pdf_link = url
            # Procura botões Visualizar/abrir ou View/open
            for a in soup.find_all("a", href=True):
                a_text = (a.get_text(strip=True) + " " + a.get("title", "")).lower()
                if "visualizar" in a_text or "abrir" in a_text or "view" in a_text or "open" in a_text or "pdf" in a_text:
                    if ".pdf" in a["href"].lower() or "bitstream" in a["href"].lower():
                        final_pdf_link = urljoin(url, a["href"])
                        break
                        
            # Se não encontrou no texto HTML e conseguimos extrair um PDF, tentar baixar e checar o PDF em si
            if final_pdf_link != url:
                try:
                    pdf_resp = requests.get(final_pdf_link, headers=headers, timeout=20, verify=False)
                    if b"%PDF" in pdf_resp.content[:10]:
                        with pdfplumber.open(io.BytesIO(pdf_resp.content)) as pdf:
                            for i in range(min(15, len(pdf.pages))):
                                text = pdf.pages[i].extract_text()
                                if text:
                                    t_lower = text.lower()
                                    if self._check_ppg_match(expected_ppg, text):
                                        is_valid = True
                                    if not founded_type:
                                        if "disserta" in t_lower or "master" in t_lower or "dissertation" in t_lower:
                                            founded_type = "Dissertação"
                                        elif "tese" in t_lower or "thesis" in t_lower or "theses" in t_lower or "doctoral" in t_lower:
                                            founded_type = "Tese"
                                            
                                    if not pdf_kws:
                                        pdf_kws = self._extract_pdf_keywords(text)
                                            
                                    if is_valid and founded_type and pdf_kws:
                                        break
                except Exception:
                    pass

            return is_valid, final_pdf_link, founded_type, pdf_kws

        except Exception as e:
            print(f"      [DEBUG] Erro em check_external_link: {e}")
            return False, url, None, None

    def _extract_details(self, driver, detail_url: str, expected_ppg: str, title: str) -> Optional[Dict[str, Any]]:
        # Não faremos o bloco try-except geral aqui para deixar o erro propagar e o Fênix capturar
        driver.get(detail_url)
        time.sleep(4) 
        
        soup = BeautifulSoup(driver.page_source, "html.parser")
        
        dados = {
            "titulo": title,
            "autor": None,
            "orientador": None,
            "coorientador": "N/A",
            "ano": None,
            "resumo": None,
            "tipo_documento": None,
            "assuntos": None,
            "palavras_chave": None,
            "link_pdf": None,
            "caminho_local": None,
            "fonte_url": detail_url,
            "referencia": None,
            "ppg_name": "Programa de Pós-graduação em " + expected_ppg,
            "autores_secundarios": "",
            "_resumo_is_pt": False
        }

        from urllib.parse import urlparse, parse_qs
        
        # 1. Extração Precisa por IDs (Descoberto via Visual Agent)
        
        # Resumo (Abstract) - id="Ab"
        abs_h3s = soup.find_all("h3", id="Ab")
        resumos = []
        for h3 in abs_h3s:
            ul = h3.find_next_sibling("ul")
            if ul:
                texto = ul.get_text(" ", strip=True)
                if not re.match(r'(?i)^(Resumo )?(outro idioma|other language)', texto):
                    texto = re.sub(r'(?i)^Resumo\s*[:\-]*\s*', '', texto).strip()
                    texto = re.sub(r'(?i)^\s*\d+\s*(?:f|p)\.?(?:\s*:?\s*il\.?)?\s*', '', texto)
                    texto = re.sub(r'(?i)^\s*digital\s+', '', texto)
                    resumos.append(texto)
        if resumos:
            dados["resumo"] = "\n\n".join(resumos)
            
        # Assuntos - id="Su"
        su_h3 = soup.find("h3", id="Su")
        if su_h3:
            ul = su_h3.find_next_sibling("ul")
            if ul:
                assuntos = []
                for a_tag in ul.find_all("a"):
                    text = a_tag.get_text(" ", strip=True)
                    text = re.sub(r'[^\w\s\-]', '', text).strip()
                    if text: assuntos.append(text)
                if assuntos:
                    dados["assuntos"] = "; ".join(assuntos)
                    
        # Acesso Online - id="URL"
        url_h3 = soup.find("h3", id="URL")
        acesso_online_href = None
        if url_h3:
            ul = url_h3.find_next_sibling("ul")
            if ul:
                a_tag = ul.find("a", href=True)
                if a_tag:
                    raw_href = a_tag["href"]
                    if "linkprocessor" in raw_href or "v2-external" in raw_href:
                        parsed = urlparse(raw_href)
                        qs = parse_qs(parsed.query)
                        if "url" in qs:
                            acesso_online_href = qs["url"][0]
                    else:
                        acesso_online_href = raw_href
        
        strong_tags = soup.find_all("strong")
        observacoes_text = None
        
        def add_resumo(label_text, value_text):
            is_pt = "resumo" in label_text or "descri" in label_text
            val_limpo = re.sub(r'(?i)^(resumo|abstract|descrição|description)[:\s]*', '', value_text, count=1).strip()
            parts = re.split(r'(?i)(outro idioma:|other language:|\(Continuation\))', val_limpo)
            bloco_texto = parts[0].strip()
            
            if not bloco_texto and len(parts) > 2:
                  bloco_texto = parts[2].strip()
                  is_pt = False
            
            bloco_texto = re.sub(r'(?i)^\s*\d+\s*(?:f|p)\.?(?:\s*:?\s*il\.?)?\s*', '', bloco_texto)
            bloco_texto = re.sub(r'(?i)^\s*digital\s+', '', bloco_texto)
            
            if bloco_texto:
                  if dados["_resumo_is_pt"] and is_pt:
                       dados["resumo"] = (dados["resumo"] or "") + " " + bloco_texto
                  elif not dados["_resumo_is_pt"]:
                       if not dados["resumo"] or is_pt:
                            dados["resumo"] = bloco_texto
                            if is_pt: dados["_resumo_is_pt"] = True
        
        for strong in strong_tags:
            label = strong.get_text(strip=True).lower()
            parent = strong.parent
            if not parent:
                continue
                
            full_text = parent.get_text(" ", strip=True)
            val = full_text.replace(strong.get_text(strip=False), "", 1).strip(" :,-")
            
            if not val:
                next_sib = parent.find_next_sibling()
                if next_sib:
                    val = next_sib.get_text(" ", strip=True)

            if not val:
                continue

            if "título" == label or "title" == label:
                dados["titulo"] = val
            elif "de:" in label or ("autor" in label and "outros" not in label) or label == "authors":
                if not dados["autor"]:
                    dados["autor"] = self._invert_name(val)
            elif "outros autores" in label or "other authors" in label:
                partes = val.split(";")
                ors = []
                coors = []
                for p in partes:
                    is_coor = re.search(r'(?i)\bcoorientador[a]?\b', p)
                    p_limpo = re.sub(r'(?i)\b(orientador[a]?|coorientador[a]?)\b:?', '', p).strip()
                    if is_coor:
                        coors.append(self._invert_name(p_limpo))
                    else:
                        ors.append(self._invert_name(p_limpo))
                
                if ors: dados["orientador"] = " ; ".join(ors)
                if coors: dados["coorientador"] = " ; ".join(coors)

            elif "data" in label or "ano" in label or "em:" in label or "publication date" in label:
                year_match = re.search(r"\d{4}", val)
                if year_match:
                    dados["ano"] = int(year_match.group(0))
            elif "resumo" in label or "abstract" in label or "descri" in label or "description" in label:
                add_resumo(label, val)
            elif "observações" in label or "observacoes" in label or "notes" in label or "dissertation note" in label:
                observacoes_text = val
            elif "assunto" in label or "subject" in label or "keyword" in label or "palavra" in label:
                subjects = [s.strip() for s in parent.stripped_strings if len(s.strip()) > 1 and s.strip().lower() not in label]
                if subjects:
                    clean_subjects = [re.sub(r'[^\w\s]', '', s).strip() for s in subjects]
                    clean_subjects = [s for s in clean_subjects if s]
                    res_text = "; ".join(clean_subjects)
                    dados["assuntos"] = res_text

        # JSON Fallback
        next_data = soup.find("script", id="__NEXT_DATA__")
        if next_data and not observacoes_text: 
            try:
                json_data = json.loads(next_data.string)
                def recursive_search(obj):
                    nonlocal observacoes_text
                    if isinstance(obj, dict):
                        label_val = obj.get("label", "")
                        if isinstance(label_val, str):
                            label_val = label_val.lower()
                            value_val = obj.get("value", "") or obj.get("text", "")
                            if isinstance(value_val, list) and len(value_val) > 0 and isinstance(value_val[0], str):
                                value_val = " ".join(value_val)
                            
                            if isinstance(value_val, str) and value_val:
                                if "título" == label_val or "title" == label_val:
                                    dados["titulo"] = value_val
                                elif "observ" in label_val or "notes" in label_val:
                                    observacoes_text = value_val
                                elif "resumo" in label_val or "abstract" in label_val or "descri" in label_val or "description" in label_val:
                                    add_resumo(label_val, value_val)
                                elif "outros autores" in label_val or "other authors" in label_val:
                                    partes = value_val.split(";")
                                    ors = []
                                    coors = []
                                    for p in partes:
                                        is_coor = re.search(r'(?i)\bcoorientador[a]?\b', p)
                                        p_limpo = re.sub(r'(?i)\b(orientador[a]?|coorientador[a]?)\b:?', '', p).strip()
                                        if is_coor: coors.append(self._invert_name(p_limpo))
                                        else: ors.append(self._invert_name(p_limpo))
                                    if ors: dados["orientador"] = " ; ".join(ors)
                                    if coors: dados["coorientador"] = " ; ".join(coors)
                                elif ("autor" in label_val and "outros" not in label_val) or "authors" == label_val:
                                    if not dados["autor"]: dados["autor"] = self._invert_name(value_val)
                                elif "assunto" in label_val or "subject" in label_val or "keyword" in label_val or "palavra" in label_val:
                                    dados["assuntos"] = value_val
                                elif "data" in label_val or "publication date" in label_val:
                                    year_match = re.search(r"\d{4}", value_val)
                                    if year_match: dados["ano"] = int(year_match.group(0))

                        for k, v in obj.items():
                            recursive_search(v)
                    elif isinstance(obj, list):
                        for item in obj:
                            recursive_search(item)

                recursive_search(json_data)
            except Exception as e:
                pass


        # Se o extrator exato do ID falhou, corre o fallback heurístico:
        if not acesso_online_href:
            acesso_online = soup.find(string=re.compile(r"Acesso online|Online access|Full text|Acesso", re.IGNORECASE))
            if acesso_online:
                parent = acesso_online.parent
                for _ in range(5):
                    if not parent: break
                    a_tag = parent.find("a", href=True)
                    if a_tag:
                        h_link = a_tag["href"]
                        if "/search/results" in h_link or "auth-redirect" in h_link or "targetUrl=null" in h_link or "login" in h_link.lower():
                            break
                        else:
                            if "linkprocessor" in h_link:
                                qs = parse_qs(urlparse(h_link).query)
                                acesso_online_href = qs.get("url", [h_link])[0]
                            else:
                                acesso_online_href = h_link
                            break
                    parent = parent.parent
        
        # Estratégia B para link: Procurar por qualquer tag <a> em toda a página que aponte explicitamente para o Lume ou Handle
        if not acesso_online_href:
            for a in soup.find_all("a", href=True):
                href = a["href"].lower()
                if "lume.ufrgs.br" in href or "hdl.handle.net" in href:
                    acesso_online_href = a["href"]
                    break

        # Limpeza final de URL relativa
        if acesso_online_href and not acesso_online_href.startswith("http"):
             acesso_online_href = "https://research.ebsco.com" + acesso_online_href

        is_valid_ppg = False
        plan_b_type = None
        pdf_kws = None
        
        # Estratégia 1: Verifica PPG pelas 'Observações' (EBSCO)
        if observacoes_text and self._check_ppg_match(expected_ppg, observacoes_text):
            is_valid_ppg = True
            
        # Garante o resgate imediato do acesso_online como link_pdf padrao
        if acesso_online_href:
            dados["link_pdf"] = acesso_online_href
            
        # Estratégia 2: Validação Profunda no Repositório/PDF (Lume ou Direto)
        if not is_valid_ppg and acesso_online_href:
            print(f"    [DEBUG] Aprofundando no repositório Lume/PDF... Verificando PPG")
            is_valid_ppg, final_pdf_link, plan_b_type, pdf_kws = self._check_external_link(acesso_online_href, expected_ppg)
            if final_pdf_link and is_valid_ppg:
                dados["link_pdf"] = final_pdf_link
                
        elif is_valid_ppg and acesso_online_href:
            # Se já for válido, só executa a verificação rápida para transformar o link Repositório em link PDF .pdf
            _, final_pdf_link, plan_b_type, pdf_kws = self._check_external_link(acesso_online_href, expected_ppg)
            if final_pdf_link:
                dados["link_pdf"] = final_pdf_link

        if pdf_kws:
            dados["palavras_chave"] = pdf_kws

        if not is_valid_ppg:
            print(f"    [X] Rejeitado: '{expected_ppg}' não encontrado nas Observações nem nas 5 primeiras págs do PDF/Repositório.")
            return None

        # Resolve o tipo_documento de forma rígida
        if plan_b_type: # Se o plano B achou um tipo válido lá dentro do Lume / PDF, ele tem prioridade
            dados["tipo_documento"] = plan_b_type
        elif observacoes_text:
            obs_lower = observacoes_text.lower()
            if "disserta" in obs_lower or "master" in obs_lower or "dissertation" in obs_lower:
                dados["tipo_documento"] = "Dissertação"
            elif "tese" in obs_lower or "doctoral" in obs_lower or "thesis" in obs_lower or "theses" in obs_lower:
                dados["tipo_documento"] = "Tese"
        else:
            t_lower = title.lower()
            if "tese " in t_lower or "doctoral" in t_lower or "thesis" in t_lower or "theses" in t_lower:
                dados["tipo_documento"] = "Tese"
            elif "disserta" in t_lower or "master " in t_lower or "dissertation" in t_lower:
                dados["tipo_documento"] = "Dissertação"
                
        if not dados["tipo_documento"]:
             print(f"    [X] Rejeitado: O campo de tipo informou ser inválido ou não citou 'Tese'/'Dissertação'.")
             return None

        if dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                name_parts = dados["autor"].split()
                surname = name_parts[-1].upper()
                first_names = " ".join(name_parts[:-1])
                dados["referencia"] = f"{surname}, {first_names}. {dados['titulo']}. {dados['ano']}."
            except Exception:
                pass
                
        # Remove ponto final e padroniza separador nas palavras-chave/assuntos
        for key in ["assuntos", "palavras_chave"]:
            if dados.get(key):
                if "." in dados[key]:
                    dados[key] = dados[key].split(".")[0]
                dados[key] = dados[key].replace(" -- ", " ; ").replace(",", ";").strip()

        if dados.get("resumo"):
            # Remover aberrações de "(Continua) (Continuação)", e variações com ou sem parênteses
            resumo_texto = dados["resumo"]
            resumo_texto = re.sub(r'(?i)\(?Continua\)?\s*\(?Continuação\)?', '', resumo_texto)
            # Remove (Continua) isolado perdido no meio, apenas se for exatamente (Continua) com parênteses e não uma palavra normal
            resumo_texto = re.sub(r'(?i)\(Continua\)', '', resumo_texto) 
            resumo_texto = re.sub(r'(?i)\(Continuação\)', '', resumo_texto)
            dados["resumo"] = re.sub(r'\s{2,}', ' ', resumo_texto).strip()

        dados.pop("_resumo_is_pt", None)

        return dados

if __name__ == "__main__":
    s = UfrgsScraper()
    # Executando a raspagem completa de todas as páginas
    res = s.run()
    
    print(f"\n=== Coleta Finalizada ===")
    print(f"Encontrados: {len(res)} itens no total")
    print(f"Exibindo metadados da última tese coletada como amostra final:\n")
    if res:
        print(json.dumps(res[-1], ensure_ascii=False, indent=2))
