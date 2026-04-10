import os
import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from .base import BaseScraper
import re

class UFRJPantheonScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UFRJ"
        self.ppg_name = "Programa de Pós-graduação em Planejamento Urbano e Regional"
        self.base_url = "https://pantheon.ufrj.br"
        # URL da coleção específica do IPPUR
        self.collection_handle = "/handle/11422/80"
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs", "ufrj_pantheon")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    def _extract_details(self, detail_url: str) -> Optional[Dict[str, Any]]:
        try:
            # DSpace handles often have a /full metadata view
            full_metadata_url = f"{detail_url}?show=full"
            res = requests.get(full_metadata_url, timeout=30, verify=False)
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
                "fonte_url": detail_url,
                "tipo_documento": "Dissertação/Tese",
                "referencia": None,
                "caminho_local": None
            }

            meta_map = {
                "citation_title": "titulo",
                "DC.title": "titulo",
                "citation_author": "autor",
                "DC.creator": "autor",
                "citation_date": "ano",
                "DC.date.issued": "ano",
                "citation_pdf_url": "link_pdf",
                "citation_keywords": "palavras_chave",
                "DCTERMS.abstract": "resumo",
                "DC.description.abstract": "resumo",
                "DC.description": "resumo",
                "DC.type": "tipo_documento"
            }

            def is_portuguese(text):
                if not text: return False
                words = set(text.lower().split())
                pt_indicators = {"o", "a", "de", "do", "da", "em", "para", "com", "uma", "esta", "pesquisa", "objetivo"}
                return len(words.intersection(pt_indicators)) > 2

            for meta in soup.find_all('meta'):
                name = meta.get('name')
                content = meta.get('content')
                if not content: continue
                
                if name in meta_map:
                    field = meta_map[name]
                    if field == "ano":
                        match = re.search(r'\d{4}', content)
                        if match: dados["ano"] = int(match.group(0))
                    elif field == "autor":
                        dados["autor"] = self.normalize_author_name(content)
                    elif name in ["DC.subject", "citation_keywords"]:
                        # Acumular palavras-chave
                        sep = ";" if ";" in content else ","
                        kws = [k.strip() for k in content.split(sep) if k.strip()]
                        current = dados["palavras_chave"].split("; ") if dados["palavras_chave"] else []
                        for k in kws:
                            if k.lower() not in [c.lower() for c in current]:
                                current.append(k)
                        dados["palavras_chave"] = "; ".join(current)
                    elif field == "resumo":
                        # Lógica de prioridade: Se já temos um resumo e ele é PT, não troca por um EN
                        if is_portuguese(content):
                            dados["resumo"] = content
                        elif not dados["resumo"]:
                            dados["resumo"] = content
                    elif field == "tipo_documento":
                        val = content.lower()
                        if 'tese' in val or 'thesis' in val: dados["tipo_documento"] = "Tese"
                        elif 'disserta' in val or 'dissertation' in val: dados["tipo_documento"] = "Dissertação"
                    else:
                        dados[field] = content

            # Normalização final das palavras-chave
            if dados["palavras_chave"]:
                # Garante separação por ; e remove duplicatas/espaços
                kw_list = [k.strip() for k in dados["palavras_chave"].split(';') if k.strip()]
                unique_kws = []
                for k in kw_list:
                    if k.lower() not in [u.lower() for u in unique_kws]:
                        unique_kws.append(k)
                dados["palavras_chave"] = "; ".join(unique_kws)

            # 2. Mapeamento Adicional via Tabela (Fallback e Campos Específicos como Orientador)
            rows = soup.find_all('tr', class_='ds-table-row')
            for row in rows:
                label_cell = row.find('td', class_='label-cell')
                value_cell = row.find('td', class_='word-break')
                if not label_cell or not value_cell: continue
                
                label = label_cell.get_text(strip=True)
                value = value_cell.get_text(strip=True)
                
                # Priorizar campos que as meta tags podem não ter (Orientadores e Assuntos)
                if 'advisor' in label:
                    if not dados["orientador"]:
                        dados["orientador"] = self.normalize_author_name(value)
                    elif not dados["coorientador"]:
                        dados["coorientador"] = self.normalize_author_name(value)
                elif label == 'dc.subject':
                    if not dados["palavras_chave"]:
                        dados["palavras_chave"] = value
                    elif value not in dados["palavras_chave"]:
                        dados["palavras_chave"] += f"; {value}"
                elif not dados["titulo"] and label == 'dc.title':
                    dados["titulo"] = value
                elif not dados["tipo_documento"] and label == 'dc.type':
                    if 'Thesis' in value or 'Tese' in value: dados["tipo_documento"] = "Tese"
                    elif 'Dissertation' in value or 'Dissertação' in value: dados["tipo_documento"] = "Dissertação"

            # Busca o link do PDF
            # Voltamos para a página normal (não full metadata) para achar o link do arquivo
            res_normal = requests.get(detail_url, timeout=30, verify=False)
            soup_normal = BeautifulSoup(res_normal.text, 'html.parser')
            bitstreams = soup_normal.find_all('a', href=re.compile(r'/bitstream/handle/.*\.pdf'))
            if bitstreams:
                dados["link_pdf"] = f"{self.base_url}{bitstreams[0]['href']}"

            # Geração de Referência ABNT
            if dados["autor"] and dados["titulo"] and dados["ano"]:
                try:
                    name_parts = dados["autor"].split()
                    surname = name_parts[-1].upper()
                    rest = " ".join(name_parts[:-1])
                    dados["referencia"] = f"{surname}, {rest}. {dados['titulo']}. {dados['ano']}."
                except: pass

            return dados
        except Exception as e:
            print(f"Erro em {detail_url}: {e}")
            return None

    def run(self, existing_urls=None, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        print(f"--- Iniciando UFRJ Pantheon (IPPUR) ---")
        existing_urls = existing_urls or set()
        results = []
        
        current_offset = 0
        while True:
            # URL de listagem do DSpace IPPUR
            list_url = f"{self.base_url}{self.collection_handle}?offset={current_offset}"
            res = requests.get(list_url, timeout=30, verify=False)
            soup = BeautifulSoup(res.text, 'html.parser')
            
            # Localizar links de publicações na COLUNA 2 (Título)
            # Headers 't2' é o padrão DSpace observado no Pantheon para títulos
            items = [td.find('a') for td in soup.find_all('td', {'headers': 't2'}) if td.find('a')]
            
            # Fallback para o modo "recent-submissions" (artifact-title)
            if not items:
                items = [div.find('a') for div in soup.find_all('div', class_='artifact-title') if div.find('a')]

            if not items:
                break

            print(f"Processando offset {current_offset} ({len(items)} itens)...")
            
            for a in items:
                href = a.get('href', '')
                if not href: continue
                
                full_url = f"{self.base_url}{href}"
                titulo = a.get_text(strip=True)
                
                # Desduplicação por título
                if titulo.lower().strip() in existing_urls:
                    continue
                
                print(f"  Coletando: {titulo[:60]}...")
                dados = self._extract_details(full_url)
                if dados and dados.get("titulo"):
                    results.append(dados)
                    if limit and len(results) >= limit:
                        return results
                else:
                    print(f"  ⚠️ Falha ao extrair detalhes de: {full_url}")

            # Próxima página
            # O Pantheon da UFRJ usa incrementos de 15 itens por página
            current_offset += 15
            
            # Verificar se há link para a próxima página ou se a página atual trouxe resultados
            # Se a página atual trouxe menos de 15, provavelmente é a última.
            if len(items) < 15:
                break
                
        return results
