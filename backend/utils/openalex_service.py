"""
OpenAlex service — Etapa 2.x

Orquestra cache + client + regras HIGH duplo (titulo+ano).

Fluxo (correção do usuário):
  P1(ancora, pending, titulo+ano) --HIGH--> W123 --extrai A123--> works(A123) --HIGH titulo+ano--> Pk pendentes

Nenhuma escrita automática em CanonicalAuthor/openalex_author_id na Etapa 2.0;
o vínculo só é materializado após curadoria (Etapa 2.1 UI agrupada).

Todas as decisões de match usam normalize_title() idêntica a citation_parser.
"""

import json
import os
import re
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from ..database import models
from . import openalex_client


def _ttl_days() -> int:
    try:
        return int(os.getenv("OPENALEX_TTL_DAYS", "30"))
    except ValueError:
        return 30


def _now() -> datetime:
    return datetime.utcnow()


def _is_expired(expires_at: Optional[datetime]) -> bool:
    if expires_at is None:
        return True
    return _now() >= expires_at


# ---- Helpers de nome ----


def _is_abbreviated_canonical(canonical_name: str) -> bool:
    """
    Replica backend/utils/citation_parser.is_abbreviated_name sem import circular.
    "CONTI, A." / "CONTI, A. C." -> True; "CONTI, ALANA" / "BARROS, FERNANDO A. F." -> False
    """
    if not canonical_name or "," not in canonical_name:
        return False
    parts = canonical_name.split(",", 1)
    if len(parts) < 2:
        return False
    prenome = parts[1].strip()
    has_dot = "." in prenome
    words = prenome.split()
    if not words:
        return False
    all_single = all(len(w.rstrip(".")) == 1 for w in words)
    return has_dot or all_single


def _surname_initial_from_canonical(canonical_name: str) -> tuple[str, str]:
    """
    "CONTI, ALANA" -> ("CONTI", "A"); "CONTI, A." -> ("CONTI", "A")
    Reaproveita heurística de citation_parser: sobrenome antes da vírgula, inicial = primeira letra após vírgula.
    """
    if not canonical_name or "," not in canonical_name:
        return "", ""
    surname, rest = canonical_name.split(",", 1)
    surname = surname.strip().upper()
    rest = rest.strip().upper()
    if not rest:
        return surname, ""
    # pega primeira letra A-Z
    m = re.search(r"[A-Z]", rest)
    initial = m.group(0) if m else ""
    return surname, initial


def _first_prenome_token(canonical_name: str) -> str:
    """Primeiro token do prenome normalizado: "BARROS, FERNANDO A. F." -> "FERNANDO" """
    if not canonical_name or "," not in canonical_name:
        return ""
    rest = canonical_name.split(",", 1)[1].strip().upper()
    # primeiro token antes de espaço/ponto/vírgula
    token = re.split(r"[\s\.]+", rest.strip())[0] if rest.strip() else ""
    return re.sub(r"[^\w]", "", token)


def _display_name_to_surname_initial(display_name: str) -> tuple[str, str, str]:
    """
    "Alana Conti" -> ("CONTI", "A", "ALANA"); "A. Conti" -> ("CONTI", "A", "A")
    Assume último token = sobrenome, primeiro token = prenome.
    Retorna (surname, initial, first_prenome)
    """
    if not display_name:
        return "", "", ""
    parts = display_name.strip().split()
    if not parts:
        return "", "", ""
    surname = parts[-1].upper()
    surname = re.sub(r"[^\w]", "", surname)
    first = parts[0].strip()
    first_clean = re.sub(r"[^\w]", "", first.upper())
    m = re.search(r"[A-Z]", first.upper())
    initial = m.group(0) if m else ""
    return surname, initial, first_clean


def map_abbrev_to_authorship(
    abbrev_canonical: str, authorships: list[dict], ordem: Optional[int] = None
) -> Optional[dict]:
    """
    Retorna o único authorship que casa com abbrev_canonical.

    - Se primeiro prenome é inicial ("CONTI, A.", "CONTI, A. C.", "LIMA, J. F. DE"): casa por surname + initial.
    - Se primeiro prenome é completo ("BARROS, FERNANDO A. F.", "CONTI, ALANA"): exige surname + first_prenome exato,
      não só inicial — evita FERNANDO -> Fernanda. Isso corrige falso HIGH do pilot #8948.

    Se ordem for informada (1-indexed), filtra por posição (first/middle/last).
    Retorna None se 0 ou >1 matches (ambiguidade).
    """
    surname_a, initial_a = _surname_initial_from_canonical(abbrev_canonical)
    if not surname_a or not initial_a:
        return None
    first_prenome_a = _first_prenome_token(abbrev_canonical)
    # primeiro token com 1 letra = abreviado; >1 letra = nome completo (mesmo que contenha " A. F." depois)
    is_abbrev = len(first_prenome_a) == 1 if first_prenome_a else _is_abbreviated_canonical(abbrev_canonical)

    candidates = []
    for idx, auth in enumerate(authorships or []):
        dn = auth.get("display_name") or ""
        s, i, first_prenome_dn = _display_name_to_surname_initial(dn)
        if s != surname_a:
            continue
        if is_abbrev:
            if i != initial_a:
                continue
        else:
            # nome completo: exige primeiro prenome exato (evita FERNANDO -> Fernanda)
            if not first_prenome_a or not first_prenome_dn:
                continue
            if first_prenome_a != first_prenome_dn:
                continue
            # ainda exige initial coerente (redundante se first_prenome bate)
            if i != initial_a:
                continue
        # ordem opcional: verifica posição
        if ordem is not None:
            n = len(authorships)
            pos = auth.get("position")
            expected = None
            if ordem == 1:
                expected = "first"
            elif ordem == n:
                expected = "last"
            else:
                expected = "middle"
            if pos and pos != expected:
                continue
        candidates.append(auth)
    if len(candidates) == 1:
        return candidates[0]
    return None


def title_year_match_score(parsed_title: str, parsed_year: Optional[int], work: dict) -> tuple[float, str]:
    """
    Re-rank local. Retorna (score, confidence):
      1.0 + year exato => HIGH
      <1.0 ou year mismatch => MEDIUM/LOW/NO_MATCH
    Usa normalize_title idêntico ao citation_parser.
    """
    if not parsed_title or not work:
        return 0.0, "NO_MATCH"
    nt_ref = openalex_client.normalize_title(parsed_title)
    nt_work = openalex_client.normalize_title(work.get("display_name") or "")
    if not nt_ref or not nt_work:
        return 0.0, "NO_MATCH"
    # HIGH exige exato + year exato (quando year informado)
    if nt_ref == nt_work:
        if parsed_year is not None and work.get("publication_year") is not None:
            if int(parsed_year) == int(work["publication_year"]):
                return 1.0, "HIGH"
            else:
                return 0.0, "NO_MATCH"
        # sem year no work -> não pode ser HIGH (obra-primeiro exige year)
        if parsed_year is not None:
            return 0.0, "NO_MATCH"
        return 1.0, "HIGH"
    # Fuzzy: não é HIGH, retorna LOW para piloto não expandir
    return 0.0, "LOW"


# ---- Cache helpers ----


def _get_work_cache_hit(db: Session, cited_reference_id: Optional[int], title: str, year: Optional[int]) -> Optional[models.OpenAlexWorkCache]:
    # 1) por cited_reference_id se houver
    if cited_reference_id is not None:
        row = (
            db.query(models.OpenAlexWorkCache)
            .filter(models.OpenAlexWorkCache.cited_reference_id == cited_reference_id)
            .order_by(models.OpenAlexWorkCache.fetched_at.desc())
            .first()
        )
        if row and not _is_expired(row.expires_at):
            return row
    # 2) por query_title+year
    q = db.query(models.OpenAlexWorkCache).filter(
        models.OpenAlexWorkCache.query_title == title.strip(),
    )
    if year is not None:
        q = q.filter(models.OpenAlexWorkCache.query_year == year)
    else:
        q = q.filter(models.OpenAlexWorkCache.query_year.is_(None))
    row = q.order_by(models.OpenAlexWorkCache.fetched_at.desc()).first()
    if row and not _is_expired(row.expires_at):
        return row
    return None


def _put_work_cache(
    db: Session,
    cited_reference_id: Optional[int],
    title: str,
    year: Optional[int],
    work: Optional[dict],
    score: float,
    confidence: str,
) -> models.OpenAlexWorkCache:
    expires = _now() + timedelta(days=_ttl_days())
    row = models.OpenAlexWorkCache(
        cited_reference_id=cited_reference_id,
        query_title=title.strip(),
        query_year=year,
        openalex_id=(work or {}).get("openalex_id"),
        display_name=(work or {}).get("display_name"),
        publication_year=(work or {}).get("publication_year"),
        authorships_json=json.dumps((work or {}).get("authorships") or [], ensure_ascii=False),
        match_score=score,
        confidence=confidence,
        fetched_at=_now(),
        expires_at=expires,
    )
    db.add(row)
    db.flush()
    return row


def _get_author_cache_hit(db: Session, openalex_author_id: str) -> Optional[models.OpenAlexAuthorCache]:
    short = openalex_author_id.split("/")[-1] if "/" in openalex_author_id else openalex_author_id
    # busca por short ou full
    row = (
        db.query(models.OpenAlexAuthorCache)
        .filter(
            (models.OpenAlexAuthorCache.openalex_author_id == openalex_author_id)
            | (models.OpenAlexAuthorCache.openalex_author_id == f"https://openalex.org/{short}")
            | (models.OpenAlexAuthorCache.openalex_author_id == short)
        )
        .first()
    )
    if row and not _is_expired(row.expires_at):
        return row
    return None


def _put_author_cache(
    db: Session, openalex_author_id: str, display_name: Optional[str], orcid: Optional[str], works: list[dict]
) -> models.OpenAlexAuthorCache:
    # normaliza id para full URL
    full_id = openalex_author_id if openalex_author_id.startswith("http") else f"https://openalex.org/{openalex_author_id.split('/')[-1]}"
    expires = _now() + timedelta(days=_ttl_days())
    # upsert simples: remove existente expirado
    existing = db.query(models.OpenAlexAuthorCache).filter(models.OpenAlexAuthorCache.openalex_author_id == full_id).first()
    if existing:
        db.delete(existing)
        db.flush()
    # também tenta short
    short = full_id.split("/")[-1]
    existing2 = db.query(models.OpenAlexAuthorCache).filter(models.OpenAlexAuthorCache.openalex_author_id == short).first()
    if existing2:
        db.delete(existing2)
        db.flush()
    row = models.OpenAlexAuthorCache(
        openalex_author_id=full_id,
        display_name=display_name,
        orcid=orcid,
        works_json=json.dumps(works, ensure_ascii=False),
        works_count=len(works),
        fetched_at=_now(),
        expires_at=expires,
    )
    db.add(row)
    db.flush()
    return row


# ---- Evidência obra-primeiro ----


def evidence_for_reference(db: Session, cited_reference_id: int, use_cache: bool = True) -> dict:
    """
    Evidência para uma única CitedReference âncora.
    Retorna dict auditável: {confidence, match_score, work, mapped_author, cache_hit}
    Nunca escreve em CanonicalAuthor.
    """
    ref = db.query(models.CitedReference).filter(models.CitedReference.id == cited_reference_id).first()
    if not ref:
        return {"confidence": "NO_MATCH", "reason": "reference_not_found"}

    title = (ref.parsed_title or "").strip()
    year = ref.parsed_year
    if len(title) < 10 or year is None:
        return {"confidence": "NO_MATCH", "reason": "title_or_year_insufficient"}

    # identifica autor pendente da ref (se houver mais de um, piloto usa o primeiro pendente)
    # para evidência por referência, precisamos do nome abreviado e ordem
    # Busca vínculos pendentes
    from sqlalchemy import select

    pending = db.execute(
        select(models.cited_reference_authors).where(
            models.cited_reference_authors.c.cited_reference_id == ref.id,
            models.cited_reference_authors.c.validation_need == 1,
        )
    ).mappings().all()
    # sem pendência -> sem evidência necessária
    if not pending:
        return {"confidence": "NO_MATCH", "reason": "no_pending_author"}

    # pega primeiro pendente para âncora
    anchor_row = pending[0]
    anchor_author = db.query(models.CanonicalAuthor).filter(models.CanonicalAuthor.id == anchor_row["canonical_author_id"]).first()
    anchor_name = anchor_author.canonical_name if anchor_author else ""
    anchor_ordem = anchor_row["ordem"]

    if use_cache:
        hit = _get_work_cache_hit(db, cited_reference_id, title, year)
        if hit:
            try:
                authorships = json.loads(hit.authorships_json or "[]")
            except json.JSONDecodeError:
                authorships = []
            work = {
                "openalex_id": hit.openalex_id,
                "display_name": hit.display_name,
                "publication_year": hit.publication_year,
                "authorships": authorships,
            }
            mapped = map_abbrev_to_authorship(anchor_name, authorships, ordem=anchor_ordem)
            # re-valida HIGH do cache com a nova regra de primeiro prenome (corrige #8948 FERNANDO->Fernanda)
            conf = hit.confidence or "NO_MATCH"
            if conf == "HIGH" and mapped is None:
                conf = "LOW"
            return {
                "reference_id": ref.id,
                "confidence": conf,
                "match_score": hit.match_score or 0.0,
                "work": work,
                "mapped_author": mapped,
                "cache_hit": True,
                "cache_confidence_original": hit.confidence,
            }

    # busca OpenAlex — com surname_hint para assertividade (Etapa 2.x)
    # surname_hint é o sobrenome do autor pendente; melhora ranking e evita título genérico de outra área
    _surname_a, _ = _surname_initial_from_canonical(anchor_name)
    try:
        candidates = openalex_client.search_works_by_title_year(title, year, per_page=5, surname_hint=_surname_a)
    except openalex_client.OpenAlexRateLimited as e:
        db.rollback()
        return {"confidence": "NO_MATCH", "reason": "rate_limited", "retry_after": int(e.retry_after), "cache_hit": False}
    except openalex_client.OpenAlexTransient as e:
        db.rollback()
        return {"confidence": "NO_MATCH", "reason": "transient_error", "detail": str(e), "cache_hit": False}
    except openalex_client.OpenAlexConfigError as e:
        db.rollback()
        raise
    except Exception as e:
        _put_work_cache(db, cited_reference_id, title, year, None, 0.0, "NO_MATCH")
        db.commit()
        return {"confidence": "NO_MATCH", "reason": f"openalex_error: {e}"}

    best = None
    best_score = 0.0
    best_conf = "NO_MATCH"
    for c in candidates:
        score, conf = title_year_match_score(title, year, c)
        if conf == "HIGH" and score == 1.0:
            best = c
            best_score = score
            best_conf = conf
            break
        if score > best_score:
            best = c
            best_score = score
            best_conf = conf

    if best is None or best_conf != "HIGH":
        _put_work_cache(db, cited_reference_id, title, year, best, best_score, "NO_MATCH" if best is None else best_conf)
        db.commit()
        return {"confidence": "NO_MATCH", "match_score": best_score, "work": best, "cache_hit": False}

    mapped = map_abbrev_to_authorship(anchor_name, best.get("authorships") or [], ordem=anchor_ordem)
    # ambiguidade na mesma obra (2 authorships casam surname+initial) => sem expansão
    if mapped is None:
        _put_work_cache(db, cited_reference_id, title, year, best, best_score, "LOW")
        db.commit()
        return {"confidence": "LOW", "reason": "author_ambiguous_in_work", "work": best, "cache_hit": False}

    _put_work_cache(db, cited_reference_id, title, year, best, best_score, "HIGH")
    db.commit()
    return {
        "reference_id": ref.id,
        "confidence": "HIGH",
        "match_score": best_score,
        "work": best,
        "mapped_author": mapped,
        "cache_hit": False,
    }


def author_works_cached(db: Session, openalex_author_id: str, use_cache: bool = True) -> list[dict]:
    """
    Retorna works do autor, usando cache TTL 30d.
    Propaga OpenAlexRateLimited para o chamador abortar lote.
    """
    if use_cache:
        hit = _get_author_cache_hit(db, openalex_author_id)
        if hit:
            try:
                return json.loads(hit.works_json or "[]")
            except json.JSONDecodeError:
                pass
    # fetch
    try:
        works = openalex_client.get_author_works(openalex_author_id)
    except openalex_client.OpenAlexRateLimited:
        raise
    except openalex_client.OpenAlexConfigError:
        raise
    except Exception:
        return []
    # tenta preencher display_name/orcid — falhas aqui não devem abortar
    meta = None
    try:
        meta = openalex_client.get_author_meta(openalex_author_id)
    except openalex_client.OpenAlexRateLimited:
        raise
    except openalex_client.OpenAlexConfigError:
        raise
    except Exception:
        meta = None
    display_name = (meta or {}).get("display_name")
    orcid = (meta or {}).get("orcid")
    _put_author_cache(db, openalex_author_id, display_name, orcid, works)
    db.commit()
    return works


def expansion_for_anchor(db: Session, anchor_reference_id: int, use_cache: bool = True) -> dict:
    """
    Expansão 2.1: a partir de âncora HIGH, busca works do autor e encontra
    outras CitedReference pendentes cujo título+ano casem HIGH com essa lista.

    Retorna sugestão agrupada sem escrita:
    {
      "anchor": {...evidence...},
      "openalex_author_id": "https://openalex.org/A...",
      "suggestions": [
        {"reference_id": 99, "parsed_title": "...", "parsed_year": 2021,
         "author_id": 8, "author_name": "CONTI, A.", "matched_work": {...}, "confidence": "HIGH"}
      ]
    }
    """
    anchor_ev = evidence_for_reference(db, anchor_reference_id, use_cache=use_cache)
    # propaga rate_limited/transient sem downgrade para anchor_not_high
    if anchor_ev.get("reason") in ("rate_limited", "transient_error"):
        return {"anchor": anchor_ev, "suggestions": [], "reason": anchor_ev.get("reason"), "retry_after": anchor_ev.get("retry_after")}
    if anchor_ev.get("confidence") != "HIGH" or not anchor_ev.get("mapped_author"):
        return {"anchor": anchor_ev, "suggestions": [], "reason": "anchor_not_high"}

    openalex_author_id = anchor_ev["mapped_author"].get("openalex_author_id")
    if not openalex_author_id:
        return {"anchor": anchor_ev, "suggestions": [], "reason": "no_openalex_author_id"}

    # se a própria âncora foi rate_limited, propaga sem buscar works
    if anchor_ev.get("reason") == "rate_limited":
        return {"anchor": anchor_ev, "suggestions": [], "reason": "rate_limited", "retry_after": anchor_ev.get("retry_after")}

    try:
        works = author_works_cached(db, openalex_author_id, use_cache=use_cache)
    except openalex_client.OpenAlexRateLimited as e:
        db.rollback()
        return {"anchor": anchor_ev, "openalex_author_id": openalex_author_id, "suggestions": [], "reason": "rate_limited", "retry_after": int(e.retry_after)}
    except openalex_client.OpenAlexConfigError:
        raise
    # index por (normalize_title, year) para lookup O(1)
    work_index: dict[tuple[str, int], dict] = {}
    for w in works:
        nt = openalex_client.normalize_title(w.get("display_name") or "")
        y = w.get("publication_year")
        if nt and isinstance(y, int):
            work_index[(nt, int(y))] = w

    # varre pendentes (sem carregar tudo se houver muitos, limita a 500)
    from sqlalchemy import select

    pend_ref_ids = [
        r[0]
        for r in db.query(models.cited_reference_authors.c.cited_reference_id)
        .filter(models.cited_reference_authors.c.validation_need == 1)
        .distinct()
        .all()
    ]
    if not pend_ref_ids:
        return {"anchor": anchor_ev, "openalex_author_id": openalex_author_id, "suggestions": []}

    suggestions = []
    for rid in pend_ref_ids:
        # pula âncora (já é evidência)
        if rid == anchor_reference_id:
            continue
        ref = db.query(models.CitedReference).filter(models.CitedReference.id == rid).first()
        if not ref or not ref.parsed_title or ref.parsed_year is None or len(ref.parsed_title.strip()) < 10:
            continue
        nt_ref = openalex_client.normalize_title(ref.parsed_title)
        key = (nt_ref, int(ref.parsed_year))
        matched_work = work_index.get(key)
        if not matched_work:
            continue
        # verifica se o autor abreviado pendente casa com o mesmo A123 na obra correspondente
        pending_rows = db.execute(
            select(models.cited_reference_authors).where(
                models.cited_reference_authors.c.cited_reference_id == ref.id,
                models.cited_reference_authors.c.validation_need == 1,
            )
        ).mappings().all()
        for prow in pending_rows:
            ca = db.query(models.CanonicalAuthor).filter(models.CanonicalAuthor.id == prow["canonical_author_id"]).first()
            if not ca:
                continue
            mapped = map_abbrev_to_authorship(ca.canonical_name, matched_work.get("authorships") or [], ordem=prow["ordem"])
            if mapped and mapped.get("openalex_author_id") == openalex_author_id:
                suggestions.append(
                    {
                        "reference_id": ref.id,
                        "parsed_title": ref.parsed_title,
                        "parsed_year": ref.parsed_year,
                        "author_id": ca.id,
                        "author_name": ca.canonical_name,
                        "ordem": prow["ordem"],
                        "matched_work": {
                            "openalex_id": matched_work.get("openalex_id"),
                            "display_name": matched_work.get("display_name"),
                            "publication_year": matched_work.get("publication_year"),
                        },
                        "confidence": "HIGH",
                    }
                )
            # ambiguidade (0 ou >1) => não sugere

    return {
        "anchor": anchor_ev,
        "openalex_author_id": openalex_author_id,
        "suggestions": suggestions,
    }
