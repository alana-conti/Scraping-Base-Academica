import hashlib
import re
import unicodedata


def normalize_raw_text(raw_text: str) -> str:
    """Normaliza somente Unicode, espaços e caixa para comparar referências brutas."""
    text_value = unicodedata.normalize("NFKC", raw_text or "")
    return re.sub(r"\s+", " ", text_value).strip().casefold()


def raw_text_hash(raw_text: str) -> str:
    normalized = normalize_raw_text(raw_text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
