from abc import ABC, abstractmethod
import os
import re
from typing import List, Dict, Any

# Diretório padrão para downloads de PDFs (Google Drive)
DEFAULT_DOWNLOAD_DIR = os.path.join("G:\\", "Meu Drive", "Dados Academic Analytics Scraper", "Downloads PDFs Dissertações")

class BaseScraper(ABC):
    def __init__(self):
        self.university_name = "Unknown"
        self.ppg_name = "Unknown"
        self.sigla = "Unknown"
        self.region = "Unknown"
        
        # Diretório de download centralizado — pode ser sobrescrito via env var DOWNLOAD_DIR
        self.download_dir = os.environ.get("DOWNLOAD_DIR", DEFAULT_DOWNLOAD_DIR)
        try:
            if not os.path.exists(self.download_dir):
                os.makedirs(self.download_dir, exist_ok=True)
        except Exception:
            self.download_dir = os.path.abspath("./downloads_temp")
            os.makedirs(self.download_dir, exist_ok=True)

    @staticmethod
    def normalize_keywords(text: str) -> str:
        """
        Normalize keyword separators by replacing ',' and '.' with ';'.
        Also handles some basic cleanup like whitespace.
        """
        if not text:
            return None
        # Replace , and . with ;
        normalized = text.replace(',', ';').replace('.', ';')
        # Split by ; to clean individual items
        items = [item.strip() for item in normalized.split(';') if item.strip()]
        return "; ".join(items)

    @staticmethod
    def normalize_author_name(name: str) -> str:
        """
        Normalize author name:
        0. Remove academic prefixes like Dr., Prof., DR, etc.
        1. Handle inversion: 'SURNAME, Name' -> 'Name Surname'
        2. Normalize all-caps parts: 'FIGUEIREDO' -> 'Figueiredo'
        3. Remove extraneous numbers/symbols
        """
        if not name:
            return None
            
        # First, remove academic prefixes case-insensitively
        # Protects names like "Drauzio" by strictly requiring a space, dot, or symbol after the prefix
        prefix_pattern = r'^(?:(?:Dr|Dra|Prof|Profa|Me|Ma|Msc)[ªº\-]*(?:\.|\s|\-)+)+'
        name = re.sub(prefix_pattern, '', name, flags=re.IGNORECASE).strip()
            
        # Remove numbers and dots/dashes used for hierarchy
        name = re.sub(r"[0-9\-\.]", "", name).strip()
        
        # Handle inversion
        if "," in name:
            parts = name.split(",", 1)
            name = f"{parts[1].strip()} {parts[0].strip()}"
            
        # Split into words to handle capitalization
        words = name.split()
        normalized_words = []
        
        # Particles that should remain lowercase if in the middle
        particles = {"de", "da", "do", "das", "dos", "e"}
        
        for i, word in enumerate(words):
            # If word is all caps and longer than 1 char, capitalize it normally
            if word.isupper() and len(word) > 1:
                word = word.title()
            # If it's a particle, lowercase it (unless it's the first or last word)
            elif word.lower() in particles and 0 < i < len(words) - 1:
                word = word.lower()
            else:
                # Ensure first letter is capitalized even if it wasn't all caps
                word = word.capitalize() if len(word) > 0 else word
                
            normalized_words.append(word)
            
        return " ".join(normalized_words)

    @abstractmethod
    def run(self, existing_urls=None) -> List[Dict[str, Any]]:
        """
        Executes the scraping process.
        Returns a list of dictionaries, where each dictionary represents a publication
        and matches the fields required by the Publication model.
        Filters out existing publications by the list of urls if provided.
        """
        pass
