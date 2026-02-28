import os
import re
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .base import BaseScraper
from .uft import UftScraper  # Reusing UFT extraction logic

# Suppress SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class UfntScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.university_name = "UFNT"
        self.ppg_name = "Programa de Pós-graduação em Demandas Populares e Dinâmicas Regionais"
        self.base_url = "https://ufnt.edu.br/ppgdire-dissertacoes/"
        
        # We will reuse the UFT scraper's _extract_details method because UFNT 
        # stores its final data (PDFs, abstracts) on the UFT repository.
        self.uft_helper = UftScraper()
        
        self.download_dir = os.path.join(os.getcwd(), "downloads_pdfs")
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

    # ------------------------------------------------------------------ #
    #  Link discovery on UFNT                                            #
    # ------------------------------------------------------------------ #

    def _get_item_links(self) -> List[str]:
        """
        Fetch the main page at ufnt.edu.br and extract all DSpace links
        (pointing to repositorio.uft.edu.br) from within the accordions.
        """
        links: List[str] = []
        
        print(f"Buscando página principal da UFNT: {self.base_url}")
        try:
            resp = requests.get(self.base_url, timeout=30, verify=False)
            resp.encoding = 'utf-8'
            resp.raise_for_status()
        except Exception as e:
            print(f"Erro ao acessar página da UFNT: {e}")
            return links

        soup = BeautifulSoup(resp.text, "html.parser")
        
        # Find all link tags inside the accordions that point to UFT repository
        accordions = soup.find_all('div', class_='eb-accordion-content')
        for acc in accordions:
            anchors = acc.find_all('a', href=lambda h: h and 'repositorio.uft.edu.br/handle/' in h)
            for a in anchors:
                href = a.get('href').strip()
                if href not in links:
                    links.append(href)
                    
        print(f"  → {len(links)} links de dissertações encontrados nos accordions da UFNT.")
        return links

    # ------------------------------------------------------------------ #
    #  Main entry point                                                   #
    # ------------------------------------------------------------------ #

    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        print(f"\n{'='*60}")
        print(f"  UFNT Scraper — Iniciando")
        print(f"{'='*60}\n")

        all_links = self._get_item_links()
        
        existing_urls = existing_urls or set()
        
        # Filter existing
        new_links = [l for l in all_links if l not in existing_urls]
        
        print(
            f"\nTotal encontrado: {len(all_links)}. "
            f"Já existentes: {len(all_links) - len(new_links)}. "
            f"Novos para processar: {len(new_links)}"
        )

        results: List[Dict[str, Any]] = []
        
        if not new_links:
            print("Nenhum item novo para coletar na UFNT.")
            return results

        for link in tqdm(new_links, desc="Extraindo do repositório da UFT"):
            # Since UFNT dissertations are stored in UFT's DSpace, we can reuse
            # UftScraper's robust detail extraction function.
            dados = self.uft_helper._extract_details(link, forced_type="Dissertação")
            
            if dados:
                # Normalizar nomes dos autores e orientadores para seguir padrão (Primeira maiúscula, resto minúscula)
                if dados.get("autor"):
                    dados["autor"] = self.normalize_author_name(dados["autor"])
                if dados.get("orientador"):
                    dados["orientador"] = self.normalize_author_name(dados["orientador"])
                
                results.append(dados)

        print(f"\nScraping concluído. {len(results)} novas publicações extraídas para UFNT.")
        return results
