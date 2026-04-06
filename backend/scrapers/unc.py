import os
import re
import random
import string
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

try:
    from .base import BaseScraper
except ImportError:
    import sys
    sys.path.append(os.path.dirname(__file__))
    from base import BaseScraper

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class UncScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UNC"
        self.ppg_name = "Programa de Pós-graduação em Desenvolvimento Regional"
        
        self.base_url = "https://pergamum.unc.br"
        self.search_path = "/api/v2/consulta/pesquisa_geral/"
        self.marc_path = "/api/acervo/{}/marc"
        self.links_path = "/api/vinculos/links-resultado"
        
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    @staticmethod
    def _generate_shortid(length=9) -> str:
        return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

    @staticmethod
    def _clean_filename(filename: str) -> str:
        if not filename: return "unknown"
        return "".join(c for c in filename if c.isalnum() or c == " ").strip().replace(" ", "_")

    def download_pdf(self, url: str, title: str) -> Optional[str]:
        if not url: return None
        try:
            filename = f"UNC_{self._clean_filename(title)[:100]}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
            if os.path.exists(filepath):
                return filepath
                
            response = requests.get(url, stream=True, verify=False, timeout=60)
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk: f.write(chunk)
                return filepath
        except Exception as e:
            print(f"Erro ao baixar PDF {url}: {e}")
        return None

    def _clean_person_name(self, name: str) -> Optional[str]:
        """Limpeza adicional específica para nomes de orientadores no Pergamum."""
        if not name: return None
        # Remove títulos acadêmicos comuns e funções que podem estar no meio da string
        name = re.sub(r"(?i)\b(orientador|coorientador|orientadora|coorientadora|dr|dra|prof|profa|ph\.d|msc|me|ma)\b[:\s\.]*", "", name).strip()
        # Remove vírgulas residuais no final ou início
        name = name.strip(",. ")
        return self.normalize_author_name(name)

    def _get_api_headers(self, session: requests.Session) -> Dict[str, str]:
        headers = {
            "Accept": "application/json, text/plain, */*",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": f"{self.base_url}/pesquisa_geral",
        }
        
        xsrf_token = session.cookies.get("XSRF-TOKEN")
        if xsrf_token:
            headers["x-xsrf-token"] = requests.utils.unquote(xsrf_token)
            
        return headers

    def _extract_marc_field(self, marc_data: List[Dict], tag: str, subfield: str = 'a') -> Optional[str]:
        for entry in marc_data:
            if str(entry.get("paragrafo")) == tag:
                # O Pergamum usa 'secao' para o subcampo (ex: 'a', 'b', 'c')
                if entry.get("secao") == subfield or (not subfield and entry.get("secao") == 'a'):
                    val = entry.get("texto_descricao") or entry.get("descricao")
                    if val: return val.strip()
        return None

    def _extract_all_marc_subfields(self, marc_data: List[Dict], tag: str) -> List[str]:
        """Extrai todos os valores de uma tag, independente do subcampo."""
        values = []
        for entry in marc_data:
            if str(entry.get("paragrafo")) == tag:
                val = entry.get("texto_descricao") or entry.get("descricao")
                if val: values.append(val.strip())
        return values

    def _extract_details(self, cod_acervo: str, session: requests.Session) -> Optional[Dict[str, Any]]:
        marc_url = f"{self.base_url}{self.marc_path.format(cod_acervo)}"
        try:
            resp = session.get(marc_url, headers=self._get_api_headers(session), timeout=30, verify=False)
            resp.raise_for_status()
            marc_data = resp.json()
        except Exception as e:
            print(f"Erro acessando MARC para {cod_acervo}: {e}")
            return None

        dados = {
            "tipo_documento": "Dissertação",
            "autor": None, 
            "titulo": None, 
            "orientador": None,
            "coorientador": "N/A", 
            "assuntos": None, 
            "autores_secundarios": "",
            "link_pdf": None, 
            "palavras_chave": None, 
            "fonte_url": f"{self.base_url}/acervo/{cod_acervo}", 
            "ano": None,
            "caminho_local": None, 
            "resumo": None, 
            "referencia": None,
        }

        # 100$a: Autor principal
        dados["autor"] = self.normalize_author_name(self._extract_marc_field(marc_data, "100"))

        # 245$a e 245$b: Título e Subtítulo
        titulo_principal = self._extract_marc_field(marc_data, "245", "a")
        subtitulo = self._extract_marc_field(marc_data, "245", "b")
        if titulo_principal:
            # Limpa pontuação final comum em MARC (como / ou :)
            titulo_principal = titulo_principal.strip(" /:")
            if subtitulo:
                subtitulo = subtitulo.strip(" /:")
                dados["titulo"] = f"{titulo_principal} : {subtitulo}"
            else:
                dados["titulo"] = titulo_principal
        
        # 260$c ou 264$c: Ano
        ano_str = self._extract_marc_field(marc_data, "260", "c") or self._extract_marc_field(marc_data, "264", "c")
        if ano_str:
            match = re.search(r"\d{4}", ano_str)
            if match: dados["ano"] = int(match.group(0))

        # 520$a: Resumo
        dados["resumo"] = self._extract_marc_field(marc_data, "520")

        # 6XX: Assuntos
        assuntos = []
        for entry in marc_data:
            tag = str(entry.get("paragrafo") or "")
            if tag.startswith("6"):
                val = entry.get("texto_descricao") or entry.get("descricao")
                if val:
                    val = self.normalize_keywords(val)
                    assuntos.append(val)
        
        if assuntos:
            dados["assuntos"] = "; ".join(assuntos)
            dados["palavras_chave"] = self.normalize_keywords(dados["assuntos"])

        # 700 e 245$c: Orientador e Coorientador
        orientadores_encontrados = []
        coorientadores_encontrados = []
        
        # 1. Analisar Tag 700 (Entradas Secundárias)
        # Agrupar por seq_paragrafo para analisar subcampos juntos
        grupos_700 = {}
        for entry in marc_data:
            if str(entry.get("paragrafo")) == "700":
                seq = entry.get("seq_paragrafo", "1")
                if seq not in grupos_700: grupos_700[seq] = {}
                grupos_700[seq][entry.get("secao")] = entry.get("texto_descricao") or entry.get("descricao")

        for seq, subcampos in grupos_700.items():
            nome = subcampos.get("a")
            funcao = str(subcampos.get("4") or "").lower()
            texto_completo = " ".join([str(v) for v in subcampos.values() if v]).lower()
            
            if nome:
                if "orientador" in funcao or "orientador" in texto_completo:
                    if "coorientador" in funcao or "coorientador" in texto_completo:
                        coorientadores_encontrados.append(self._clean_person_name(nome))
                    else:
                        orientadores_encontrados.append(self._clean_person_name(nome))

        # 2. Analisar Tag 245$c (Responsabilidade) como Fallback ou Complemento
        resp_statement = self._extract_marc_field(marc_data, "245", "c")
        if resp_statement:
            # Buscar orientadores no texto livre
            if "orientador" in resp_statement.lower():
                # Tenta localizar padrões comuns: "Orientador: Nome", "Orientação: Nome"
                matches = re.finditer(r"(?i)orientador[a]?[:\s]+([^;.\n&]+)", resp_statement)
                for m in matches:
                    nome = m.group(1).split("coorientação")[0].split("e coorientador")[0].strip()
                    orientadores_encontrados.append(self._clean_person_name(nome))
            
            # Buscar coorientadores no texto livre
            if "coorientador" in resp_statement.lower() or "coorientação" in resp_statement.lower():
                matches = re.finditer(r"(?i)coorientador[a]?[:\s]+([^;.\n&]+)|coorientação[:\s]+([^;.\n&]+)", resp_statement)
                for m in matches:
                    nome = (m.group(1) or m.group(2)).strip()
                    coorientadores_encontrados.append(self._clean_person_name(nome))

        # Limpeza e Deduplicação
        if orientadores_encontrados:
            # Remove None e duplicatas mantendo ordem
            unicos = []
            for o in orientadores_encontrados:
                if o and o not in unicos: unicos.append(o)
            dados["orientador"] = "; ".join(unicos)
        
        if coorientadores_encontrados:
            unicos = []
            for c in coorientadores_encontrados:
                if c and c not in unicos: unicos.append(c)
            dados["coorientador"] = "; ".join(unicos)
        
        if not dados["coorientador"]:
            dados["coorientador"] = "N/A"

        # 856$u: PDF
        pdf_link = self._extract_marc_field(marc_data, "856", "u")
        if pdf_link:
            dados["link_pdf"] = pdf_link
            dados["caminho_local"] = self.download_pdf(pdf_link, dados["titulo"])

        # 502$a: Nota de tese
        nota_tese = self._extract_marc_field(marc_data, "502")
        if nota_tese:
            if "tese" in nota_tese.lower():
                dados["tipo_documento"] = "Tese"
            else:
                dados["tipo_documento"] = "Dissertação"

        # Geração de Referência ABNT
        if dados["autor"] and dados["titulo"] and dados["ano"]:
            try:
                parts = dados["autor"].split()
                if len(parts) > 1:
                    sobrenome = parts[-1].upper()
                    nomes = " ".join(parts[:-1])
                    dados["referencia"] = f"{sobrenome}, {nomes}. {dados['titulo']}. {dados['ano']}. {dados['tipo_documento']} - {self.university_name}, {dados['ano']}."
                else:
                    dados["referencia"] = f"{dados['autor'].upper()}. {dados['titulo']}. {dados['ano']}. {dados['tipo_documento']} - {self.university_name}, {dados['ano']}."
            except Exception as e:
                print(f"Erro ao gerar referência: {e}")

        return dados

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}\n  UNC (Pergamum) Scraper — Iniciando\n{'='*60}\n")
        
        session = requests.Session()
        existing_urls = existing_urls or set()
        results = []
        
        try:
            session.get(f"{self.base_url}/pesquisa_geral", verify=False, timeout=20)
        except Exception as e:
            print(f"Erro ao iniciar sessão: {e}")
            return []

        client_token = self._generate_shortid()
        search_params = {
            "termo_pesquisa": "Desenvolvimento Regional",
            "coluna_um": "LIVRE",
            "page": 1,
            "perPage": 50,
            "orderBy": "obra",
            "direction": "C",
            "fT": 6
        }
        
        try:
            first_search_url = f"{self.base_url}{self.search_path}{client_token}"
            resp = session.get(first_search_url, params=search_params, headers=self._get_api_headers(session), verify=False, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            
            session_token = data.get("sessao", client_token)
            total_registros = data.get("totalRegistros", 0)
            total_paginas = (total_registros + 49) // 50  # Divisão inteira teto para 50 itens/pag
            print(f"Sessão iniciada. Total de registros: {total_registros}. Total de páginas estimadas: {total_paginas}")
            
        except Exception as e:
            print(f"Erro na primeira busca: {e}")
            return []

        for page in range(1, total_paginas + 1):
            print(f"Processando página {page} de {total_paginas}...")
            
            if page > 1:
                search_params["page"] = page
                try:
                    search_url = f"{self.base_url}{self.search_path}{session_token}"
                    resp = session.get(search_url, params=search_params, headers=self._get_api_headers(session), verify=False, timeout=30)
                    resp.raise_for_status()
                    data = resp.json()
                except Exception as e:
                    print(f"Erro ao buscar página {page}: {e}")
                    continue

            registros = data.get("registros", [])
            if not registros:
                break
                
            for reg in tqdm(registros, desc=f"Página {page}", leave=False):
                cod_acervo = str(reg.get("cod_acervo"))
                titulo = reg.get("descricao")
                
                # O título pode vir com destaque HTML
                titulo_clean = BeautifulSoup(titulo, "html.parser").get_text() if titulo else ""
                
                if titulo_clean and titulo_clean.strip().lower() in existing_urls:
                    continue
                
                detalhes = self._extract_details(cod_acervo, session)
                if detalhes:
                    results.append(detalhes)
        
        print(f"\nScraping concluído. {len(results)} novas publicações extraídas para UNC.")
        return results
