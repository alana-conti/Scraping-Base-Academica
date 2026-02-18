from abc import ABC, abstractmethod
from typing import List, Dict, Any

class BaseScraper(ABC):
    def __init__(self):
        self.university_name = "Unknown"

    @abstractmethod
    def run(self) -> List[Dict[str, Any]]:
        """
        Executes the scraping process.
        Returns a list of dictionaries, where each dictionary represents a publication
        and matches the fields required by the Publication model.
        """
        pass
