"""
OpenAlex client — Etapa 2.x

Responsabilidade: HTTP puro contra api.openalex.org, sem acesso a DB.
Toda decisão de confiança/rerank fica em openalex_service.py.

Autenticação: exige OPENALEX_API_KEY (Bearer) via env — https://help.openalex.org/api/authentication/.
Quota 10× vs anon, 429 por daily budget ou >100 req/s, headers X-RateLimit-*.
"""

import os
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Optional

import requests
from dotenv import load_dotenv

load_dotenv()

OPENALEX_BASE = "https://api.openalex.org"
DEFAULT_TIMEOUT = 10  # segundos
DEFAULT_RETRIES = 1
DEFAULT_PER_PAGE_WORK = 5
DEFAULT_PER_PAGE_AUTHOR_WORKS = 50


class OpenAlexRateLimited(Exception):
    """429 — quota/burst esgotada. Não deve ser cacheado como NO_MATCH."""

    def __init__(self, retry_after: int = 60, message: str = "OpenAlex rate limited"):
        super().__init__(message)
        self.retry_after = int(retry_after) if retry_after else 60


class OpenAlexTransient(Exception):
    """5xx / timeout — erro transitório."""

    pass


class OpenAlexConfigError(RuntimeError):
    """OPENALEX_API_KEY ausente."""

    pass


def _get_api_key() -> Optional[str]:
    return os.getenv("OPENALEX_API_KEY")


def _require_api_key() -> str:
    key = _get_api_key()
    if not key or len(key.strip()) < 10:
        raise OpenAlexConfigError(
            "OPENALEX_API_KEY é obrigatório. Gere em https://openalex.org/settings/api e configure OPENALEX_API_KEY no .env"
        )
    return key.strip()


def _headers() -> dict:
    # Bearer é o método recomendado em https://help.openalex.org/api/authentication/
    # Também aceita ?api_key=, mas header evita vazar em logs/URL.
    return {
        "User-Agent": "Scraping-Base-Academica/1.0",
        "Accept": "application/json",
        "Authorization": f"Bearer {_require_api_key()}",
    }


def _parse_retry_after(resp: requests.Response) -> int:
    raw = resp.headers.get("Retry-After") or resp.headers.get("retry-after")
    if raw is None:
        return 60
    raw = str(raw).strip()
    try:
        return max(1, int(raw))
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = (dt - datetime.now(timezone.utc)).total_seconds()
        return max(1, int(delta)) if delta > 0 else 60
    except Exception:
        return 60


def _request_with_retry(url: str, params: dict, timeout: int = DEFAULT_TIMEOUT, retries: int = DEFAULT_RETRIES) -> requests.Response:
    # 429 não deve fazer retry cego — Retry-After pode ser >3000s; respeita X-RateLimit-Reset
    last_exc = None
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, params=params, headers=_headers(), timeout=timeout)
            if resp.status_code == 429:
                raise OpenAlexRateLimited(retry_after=_parse_retry_after(resp))
            if resp.status_code in (500, 502, 503, 504) and attempt < retries:
                time.sleep(0.5 * (attempt + 1))
                continue
            resp.raise_for_status()
            return resp
        except OpenAlexRateLimited:
            raise
        except requests.RequestException as e:
            last_exc = e
            # após esgotar retries, classifica 5xx/timeout como transient
            if attempt < retries:
                time.sleep(0.5 * (attempt + 1))
                continue
            # tenta extrair status para decidir tipo
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status in (500, 502, 503, 504):
                raise OpenAlexTransient(str(e)) from e
            raise
    if last_exc:
        # sem resposta (timeout/dns)
        raise OpenAlexTransient(str(last_exc)) from last_exc
    raise RuntimeError("unreachable retry path")


# ---- Normalização compatível com citation_parser.normalize_title ----


def normalize_title(title: str) -> str:
    if not title:
        return ""
    t = title.lower().strip()
    t = re.sub(r"[^\w\s]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t


def _extract_year(work: dict) -> Optional[int]:
    # OpenAlex usa publication_year
    y = work.get("publication_year")
    if isinstance(y, int):
        return y
    # fallback: publication_date YYYY-MM-DD
    pd = work.get("publication_date") or ""
    m = re.match(r"^(\d{4})", str(pd))
    if m:
        try:
            return int(m.group(1))
        except ValueError:
            return None
    return None


def _extract_title(work: dict) -> str:
    return work.get("display_name") or work.get("title") or ""


def _extract_authorships(work: dict) -> list[dict]:
    """
    Retorna lista normalizada de authorships:
    [{"openalex_author_id": "https://openalex.org/A...", "display_name": "Alana Conti", "orcid": "...", "position": "first"}]
    """
    raw = work.get("authorships") or []
    out = []
    for a in raw:
        author = a.get("author") or {}
        out.append(
            {
                "openalex_author_id": author.get("id"),
                "display_name": author.get("display_name") or "",
                "orcid": author.get("orcid"),
                "position": a.get("author_position") or a.get("position"),
            }
        )
    return out


# ---- API pública ----


def _extract_doi(work_raw: dict) -> Optional[str]:
    return work_raw.get("doi") or work_raw.get("ids", {}).get("doi")


def search_works_by_title_year(
    title: str,
    year: Optional[int],
    per_page: int = DEFAULT_PER_PAGE_WORK,
    timeout: int = DEFAULT_TIMEOUT,
    surname_hint: Optional[str] = None,
) -> list[dict]:
    """
    Busca Works por title.search + publication_year (+ filtros de assertividade).

    Filtros adicionais para reduzir falso HIGH:
    - is_paratext:false + is_retracted:false (exclui editoriais/retratados)
    - surname_hint: reservado para uso futuro via `search` (não via `filter`, que não suporta
      display_name.search para works). Atualmente ignorado para evitar 400 — a assertividade
      vem do rerank local + validação de authorship em openalex_service.
    - DOI não é buscado aqui; rerank local em openalex_service já valida normalize_title exato + year.

    Retorna lista já normalizada: [{"openalex_id", "display_name", "publication_year", "authorships", "doi", "raw"}]
    Ordenação é a do OpenAlex (relevância); rerank local fica no service.
    """
    _require_api_key()
    if not title or len(title.strip()) < 10:
        return []
    filters = [f'title.search:"{title.strip()}"']
    if year is not None:
        filters.append(f"publication_year:{int(year)}")
    # assertividade: exclui paratext/retratados (suportado)
    filters.append("is_paratext:false")
    filters.append("is_retracted:false")
    # surname_hint intencionalmente não adicionado como filter (OpenAlex não suporta
    # authorships.author.display_name.search para works — retorna 400). Mantido como
    # parâmetro reservado para futura heurística via `search` ou validação local.
    _ = surname_hint  # evita unused
    params = {
        "filter": ",".join(filters),
        "per-page": per_page,
        "select": "id,display_name,publication_year,publication_date,authorships,doi,ids",
    }
    resp = _request_with_retry(f"{OPENALEX_BASE}/works", params=params, timeout=timeout)
    data = resp.json()
    results = data.get("results") or []
    normalized = []
    for w in results:
        normalized.append(
            {
                "openalex_id": w.get("id"),
                "display_name": _extract_title(w),
                "publication_year": _extract_year(w),
                "authorships": _extract_authorships(w),
                "doi": _extract_doi(w),
                "raw": w,
            }
        )
    return normalized


def search_work_by_doi(doi: str, timeout: int = DEFAULT_TIMEOUT) -> Optional[dict]:
    """
    Busca direta por DOI (máxima assertividade). Retorna work normalizado ou None.
    Uso futuro: quando CitedReference.parsed_doi estiver preenchido (Etapa 4).
    """
    _require_api_key()
    if not doi:
        return None
    doi = doi.strip()
    # Normaliza https://doi.org/10.xxxx -> 10.xxxx
    m = re.search(r"(10\.\d+/.+)", doi)
    doi_norm = m.group(1) if m else doi
    try:
        resp = _request_with_retry(f"{OPENALEX_BASE}/works/doi:{doi_norm}", params={}, timeout=timeout, retries=0)
        w = resp.json()
        return {
            "openalex_id": w.get("id"),
            "display_name": _extract_title(w),
            "publication_year": _extract_year(w),
            "authorships": _extract_authorships(w),
            "doi": _extract_doi(w),
            "raw": w,
        }
    except requests.RequestException:
        return None


def get_author_works(
    openalex_author_id: str,
    per_page: int = DEFAULT_PER_PAGE_AUTHOR_WORKS,
    max_pages: int = 2,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[dict]:
    """
    Lista obras de um autor OpenAlex. Pagina até max_pages (default 2 => até 100 obras).
    Retorna lista normalizada igual a search_works.
    """
    _require_api_key()
    if not openalex_author_id:
        return []
    # Normaliza https://openalex.org/A... -> A...
    author_short = openalex_author_id.split("/")[-1] if "/" in openalex_author_id else openalex_author_id
    if not author_short.startswith("A"):
        # permite passar já short
        author_short = openalex_author_id
    all_works: list[dict] = []
    cursor = "*"
    for _ in range(max_pages):
        params = {
            "filter": f"author.id:{author_short}",
            "per-page": per_page,
            "cursor": cursor,
            "select": "id,display_name,publication_year,publication_date,authorships",
        }
        resp = _request_with_retry(f"{OPENALEX_BASE}/works", params=params, timeout=timeout)
        data = resp.json()
        results = data.get("results") or []
        for w in results:
            all_works.append(
                {
                    "openalex_id": w.get("id"),
                    "display_name": _extract_title(w),
                    "publication_year": _extract_year(w),
                    "authorships": _extract_authorships(w),
                    "raw": w,
                }
            )
        meta = data.get("meta") or {}
        next_cursor = meta.get("next_cursor")
        if not next_cursor or not results:
            break
        cursor = next_cursor
        # OpenAlex usa cursor pagination; se não houver next_cursor, para.
        if cursor is None:
            break
    return all_works


def get_author_meta(openalex_author_id: str, timeout: int = DEFAULT_TIMEOUT) -> Optional[dict]:
    """
    Busca metadados do autor (display_name, orcid) para preencher cache.
    """
    _require_api_key()
    if not openalex_author_id:
        return None
    # Aceita full URL ou short id
    author_path = openalex_author_id if openalex_author_id.startswith("http") else f"{OPENALEX_BASE}/authors/{openalex_author_id.split('/')[-1]}"
    # Se já é full URL, usa direto
    url = author_path if author_path.startswith("http") else f"{OPENALEX_BASE}/authors/{openalex_author_id}"
    try:
        resp = _request_with_retry(url, params={}, timeout=timeout, retries=0)
        data = resp.json()
        return {
            "openalex_author_id": data.get("id"),
            "display_name": data.get("display_name"),
            "orcid": data.get("orcid"),
            "raw": data,
        }
    except requests.RequestException:
        return None
