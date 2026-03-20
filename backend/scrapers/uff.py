import time
import re
import urllib3
import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any
from .base import BaseScraper

class UffScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UFF"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional, Ambiente e Políticas Públicas"
        self.base_url = "https://ppgdap.uff.br/1022-2/"
        self.region = "Sudeste"
        
        # Disable insecure request warnings for uff.br
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        existing_urls = existing_urls or set()
        results = []

        print(f"\n--- Iniciando scraper UFF PPGDAP (Novo Formato) ---")
        
        try:
            # 1. Obter links dos anos
            response = requests.get(self.base_url, verify=False, timeout=15)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find links that look like years in the main content
            year_links = []
            for a in soup.find_all('a'):
                href = a.get('href')
                text = a.text.strip()
                if href and 'ppgdap.uff.br' in href and (text.isdigit() or '20' in text):
                    # verify it's a 4 digit year or similar
                    if re.match(r'^20\d{2}$', text) or '20' in text:
                        if href not in year_links:
                            year_links.append(href)
            
            # Fallback se não encontrar
            if not year_links:
                print("Não foi possível encontrar links de anos dinamicamente. Usando fallback.")
                year_links = [
                    "https://ppgdap.uff.br/920-2/", # 2018
                    "https://ppgdap.uff.br/2019-2/", # 2019
                    "https://ppgdap.uff.br/902-2/", # 2020
                    "https://ppgdap.uff.br/2021-2/", # 2021
                    "https://ppgdap.uff.br/2022-2/", # 2022
                    "https://ppgdap.uff.br/2023-2/", # 2023
                    "https://ppgdap.uff.br/1204-2/", # 2024
                ]
                
            print(f"Encontrados {len(year_links)} links de anos: {year_links}")
            
            # 2. Iterar sobre cada ano e extrair publicações
            for year_url in year_links:
                print(f"Processando página: {year_url}")
                try:
                    resp = requests.get(year_url, verify=False, timeout=15)
                    resp.raise_for_status()
                    year_soup = BeautifulSoup(resp.text, 'html.parser')
                    
                    page_results = self._parse_year_page(year_soup, year_url, existing_urls)
                    results.extend(page_results)
                    print(f"  Coletadas {len(page_results)} dissertações nesta página.")
                except Exception as e:
                    print(f"  Erro ao processar página {year_url}: {e}")
                
                time.sleep(1) # Be polite
                
        except Exception as e:
            print(f"Erro principal do scraper: {e}")

        print(f"\nScraping finalizado. Total coletado: {len(results)}")
        return results

    def _extract_pdf_from_riuff(self, riuff_url: str) -> str:
        """
        Fetches the RIUFF page and extracts the bitstream PDF link.
        """
        try:
            resp = requests.get(riuff_url, verify=False, timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, 'html.parser')
            pdf_link = soup.select_one('a[href*="/bitstream/"]')
            if pdf_link:
                href = pdf_link.get('href')
                if not href.startswith('http'):
                    href = f"https://app.uff.br{href}"
                return href
        except Exception as e:
            print(f"  [!] Erro ao tentar extrair PDF do RIUFF {riuff_url}: {e}")
        return riuff_url  # Retorna a url original em caso de falha

    def _search_riuff_by_title(self, titulo: str) -> str:
        """
        Busca o título diretamente no RIUFF e retorna o PDF se encontrar.
        """
        import urllib.parse
        search_query = urllib.parse.quote(titulo)
        # O RIUFF geralmente usa o endpoint /discover ou /simple-search
        search_url = f"https://app.uff.br/riuff/discover?query={search_query}"
        
        try:
            resp = requests.get(search_url, verify=False, timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            # Procurar links para itens (contém /handle/)
            results = soup.select('a[href*="/handle/"]')
            for a in results:
                href = a.get('href')
                text = a.text.strip()
                
                # Se o texto do link não for vazio e for grande o suficiente, checar similaridade
                if text and len(text) > 10:
                    text_norm = text.lower()
                    titulo_norm = titulo.lower()
                    
                    # Verificação simples de substring (título dentro do texto do link ou vice-versa)
                    if titulo_norm in text_norm or text_norm in titulo_norm:
                        if not href.startswith('http'):
                            item_url = f"https://app.uff.br{href}"
                        else:
                            item_url = href
                        
                        return self._extract_pdf_from_riuff(item_url)
            return None
        except Exception as e:
             # Retorna None silenciosamente se não encontrar
            return None

    def _parse_year_page(self, soup: BeautifulSoup, page_url: str, existing_urls: set) -> List[Dict[str, Any]]:
        page_results = []
        
        # 1. Extrair os links invisíveis do Divi Theme (et_link_options_data)
        import json
        link_options = {}
        script_tags = soup.find_all('script')
        for script in script_tags:
            if script.string and 'et_link_options_data' in script.string:
                match = re.search(r'var\s+et_link_options_data\s*=\s*(\[.*?\]);', script.string, flags=re.DOTALL)
                if match:
                    try:
                        data = json.loads(match.group(1))
                        for item in data:
                            if 'class' in item and 'url' in item:
                                link_options[item['class']] = item['url']
                    except Exception as e:
                        print(f"  [!] Erro ao parsear et_link_options_data: {e}")
                break
                
        # Manter as tags originais completas para poder extrair links <a>
        p_elements = soup.find_all('p')
        valid_elements = [p for p in p_elements if p.text.strip()]
        
        i = 0
        while i < len(valid_elements):
            p_elem = valid_elements[i]
            text = p_elem.text.strip()
            
            if text.startswith("Aprovada em:"):
                # Achamos um registro!
                
                titulo = ""
                autor = ""
                link_pdf = None
                
                if i >= 2:
                    p_titulo = valid_elements[i-1]
                    titulo = p_titulo.text.strip()
                    p_autor = valid_elements[i-2]
                    autor = p_autor.text.strip()
                    
                    # Às vezes tem uma indicação do ano perdida ali, ignorar se for dígito
                    if autor.isdigit() and i >= 3:
                        p_titulo = valid_elements[i-2]
                        titulo = p_titulo.text.strip()
                        p_autor = valid_elements[i-3]
                        autor = p_autor.text.strip()
                        
                    # Procurar links no título ou autor
                    a_tag = p_titulo.find('a')
                    if a_tag and a_tag.get('href'):
                        link_pdf = a_tag.get('href')
                    else:
                        a_tag_autor = p_autor.find('a')
                        if a_tag_autor and a_tag_autor.get('href'):
                            link_pdf = a_tag_autor.get('href')
                            
                    # Se não achou na tag <a>, olhar no dicionário Javascript do Divi
                    if not link_pdf:
                        parent_div = p_elem.find_parent('div', class_=re.compile(r'et_pb_text_\d+'))
                        if parent_div:
                            classes = parent_div.get('class', [])
                            for cls in classes:
                                if cls in link_options:
                                    link_pdf = link_options[cls]
                                    break
                            
                    # Tratar links para o RIUFF processando a página interna deles
                    if link_pdf and ("riuff" in link_pdf.lower() or "app.uff.br" in link_pdf.lower()):
                        link_pdf = self._extract_pdf_from_riuff(link_pdf)
                        
                # Data e Ano
                date_str = text.replace("Aprovada em:", "").strip()
                ano = None
                year_match = re.search(r'\d{4}', date_str)
                if year_match:
                    ano = int(year_match.group(0))
                
                # Ignorar caso não tenha título válido
                if len(titulo) < 10:
                    i += 1
                    continue
                
                title_norm = titulo.strip().lower()
                if title_norm in existing_urls:
                    print(f"  [.] Pulando (já processado): {titulo[:60]}...")
                    i += 1
                    continue
                
                # Avançar para coletar Banca
                banca = ""
                orientador = ""
                coorientador = "N/A"
                i += 1
                if i < len(valid_elements) and valid_elements[i].text.strip().startswith("Banca:"):
                    banca = valid_elements[i].text.strip().replace("Banca:", "").strip()
                    
                    orientador_match = re.search(r'([^\,]+)\s*\([^\)]*Orientador[^\)]*\)', banca, flags=re.IGNORECASE)
                    if orientador_match:
                        orientador = orientador_match.group(1).strip()
                        orientador = re.sub(r'^(?:Dr[aaoªº]?\.?\s+|Prof[aaoªº]?\.?\s+)+', '', orientador, flags=re.IGNORECASE).strip()
                    else:
                        orientador = banca.split(',')[0].strip()
                        orientador = re.sub(r'^(?:Dr[aaoªº]?\.?\s+|Prof[aaoªº]?\.?\s+)+', '', orientador, flags=re.IGNORECASE).strip()

                    coorient_match = re.search(r'([^\,]+)\s*\([^\)]*Coorientador[^\)]*\)', banca, flags=re.IGNORECASE)
                    if coorient_match:
                        coorient_raw = coorient_match.group(1).strip()
                        coorient_raw = re.sub(r'^(?:Dr[aaoªº]?\.?\s+|Prof[aaoªº]?\.?\s+)+', '', coorient_raw, flags=re.IGNORECASE).strip()
                        coorientador = coorient_raw
                
                # Construir Resumo 
                resumo_text = ""
                while i + 1 < len(valid_elements) and not valid_elements[i+1].text.strip().startswith("Palavras-chave:"):
                    i += 1
                    cur_text = valid_elements[i].text.strip()
                    if cur_text.lower() == "resumo" or cur_text.lower() == "abstract":
                        continue
                    if cur_text.startswith("Aprovada em:") or cur_text.startswith("Banca:"):
                        i -= 1 # Volta um passo para não perder próximo registro
                        break
                    resumo_text += cur_text + " "
                
                resumo_text = resumo_text.strip()
                resumo_text = re.sub(r'\s+', ' ', resumo_text)
                
                # Construir Palavras-chave
                palavras_chave = ""
                if i + 1 < len(valid_elements) and valid_elements[i+1].text.strip().startswith("Palavras-chave:"):
                    i += 1
                    palavras_chave = valid_elements[i].text.strip().replace("Palavras-chave:", "").strip()
                    parts = [p.strip() for p in re.split(r'[,.\;]', palavras_chave) if p.strip()]
                    palavras_chave = "; ".join(parts)
                
                autor_norm = self.normalize_author_name(autor)
                orientador_norm = self.normalize_author_name(orientador)
                if coorientador != "N/A":
                    coorientador_norm = self.normalize_author_name(coorientador)
                else:
                    coorientador_norm = "N/A"
                
                referencia = None
                if autor_norm and titulo and ano:
                    try:
                        names = autor_norm.split()
                        if len(names) > 0:
                            surname = names[-1].upper()
                            initials_parts = []
                            for n in names[:-1]:
                                if len(n) > 2:
                                    if n.lower() not in ["da", "de", "do", "das", "dos", "e"]:
                                        initials_parts.append(f"{n[0].upper()}.")
                                    else:
                                        initials_parts.append(n)
                                else:
                                    initials_parts.append(n)
                            initials = " ".join(initials_parts)
                            referencia = f"{surname}, {initials}. {titulo}. {ano}."
                    except Exception:
                        pass
                
                # FALLBACK ESTRATÉGICO: Se ainda não tiver PDF, pesquisa o título lá no RIUFF!
                if not link_pdf:
                    print(f"  [~] Buscando PDF do RIUFF por título para: {titulo[:40]}...")
                    link_pdf = self._search_riuff_by_title(titulo)
                    if link_pdf:
                        print("      -> Sucesso! PDF encontrado via busca.")

                pub_data = {
                    "tipo_documento": "Dissertação",
                    "autor": autor_norm,
                    "titulo": titulo,
                    "orientador": orientador_norm or "N/A",
                    "coorientador": coorientador_norm,
                    "assuntos": palavras_chave,
                    "autores_secundarios": banca,
                    "link_pdf": link_pdf,
                    "palavras_chave": palavras_chave,
                    "fonte_url": page_url,
                    "ano": ano,
                    "caminho_local": None,
                    "resumo": resumo_text,
                    "referencia": referencia,
                }
                
                page_results.append(pub_data)
                existing_urls.add(title_norm)
                print(f"  [+] Coletado: {titulo[:60]}... (PDF: {'Sim' if link_pdf else 'Não'})")
            
            i += 1
            
        return page_results

if __name__ == "__main__":
    scraper = UffScraper()
    results = scraper.run()
    # Print a more formatted result for the first one for debugging
    if results:
        res = results[0]
        print("\nExemplo do primeiro resultado:")
        for k, v in res.items():
            if k == 'resumo' and v:
                print(f"{k}: {v[:100]}...")
            else:
                print(f"{k}: {v}")

