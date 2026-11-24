from sqlalchemy.orm import Session, joinedload
from typing import Optional, List, Dict
from datetime import datetime
from . import models
import os
import re
from collections import defaultdict, Counter
from dotenv import load_dotenv
from ..utils.keyword_normalizer import KeywordNormalizer
from ..utils.cache import analytics_cached, topology_cached, stats_cached

load_dotenv()

EXCEL_PATH = os.getenv("EXCEL_PATH", "").strip()

# Instância global do normalizador para as análises
normalizer = KeywordNormalizer()


def get_or_create_university(db: Session, name: str, region: str = None):
    uni = db.query(models.University).filter(models.University.name == name).first()
    if not uni:
        uni = models.University(name=name, region=region)
        db.add(uni)
        db.commit()
        db.refresh(uni)
    return uni


def get_or_create_ppg(db: Session, name: str, university_id: int):
    ppg = (
        db.query(models.PPG)
        .filter(
            models.PPG.nome_programa == name, models.PPG.university_id == university_id
        )
        .first()
    )
    if not ppg:
        ppg = models.PPG(nome_programa=name, university_id=university_id)
        db.add(ppg)
        db.commit()
        db.refresh(ppg)
    return ppg


def create_publication(db: Session, publication_data: dict, ppg_id: int):
    # Check if exists by title to avoid duplicates
    existing = (
        db.query(models.Publication)
        .filter(models.Publication.titulo == publication_data.get("titulo"))
        .first()
    )

    if existing:
        # Função auxiliar para verificar se o campo está vazio ou N/A
        def is_empty_or_na(val):
            return val is None or str(val).strip().upper() in ("", "N/A")

        # Update existing fields only if they were previously null or 'N/A'
        if is_empty_or_na(existing.titulo):
            existing.titulo = publication_data.get("titulo", existing.titulo)
        if is_empty_or_na(existing.link_pdf):
            existing.link_pdf = publication_data.get("link_pdf", existing.link_pdf)
        if is_empty_or_na(existing.resumo):
            existing.resumo = publication_data.get("resumo", existing.resumo)
        if is_empty_or_na(existing.palavras_chave):
            existing.palavras_chave = publication_data.get(
                "palavras_chave", existing.palavras_chave
            )
        if is_empty_or_na(existing.referencia):
            existing.referencia = publication_data.get(
                "referencia", existing.referencia
            )
        if is_empty_or_na(existing.coorientador):
            existing.coorientador = publication_data.get(
                "coorientador", existing.coorientador
            )
        if is_empty_or_na(existing.orientador):
            existing.orientador = publication_data.get(
                "orientador", existing.orientador
            )

        if publication_data.get("ano"):
            existing.ano = publication_data.get("ano")

        print(
            f"DEBUG: Updating existing record for Title: {publication_data.get('titulo')} / URL: {publication_data.get('fonte_url')}"
        )
        db.commit()
        db.refresh(existing)
        return existing

    print(
        f"DEBUG: Creating new record for Title: {publication_data.get('titulo')} / URL: {publication_data.get('fonte_url')}"
    )
    db_pub = models.Publication(**publication_data, ppg_id=ppg_id)
    db.add(db_pub)
    db.commit()
    db.refresh(db_pub)
    return db_pub


from sqlalchemy import func, or_


def get_publications(
    db: Session,
    skip: int = 0,
    limit: Optional[int] = 100,
    type_filter: str = None,
    sort_by: str = "id",
    order: str = "asc",
    filters: dict = None,
    search: str = None,
):
    query = db.query(models.Publication).options(
        joinedload(models.Publication.ppg).joinedload(models.PPG.university)
    )

    if type_filter and type_filter != "all":
        query = query.filter(models.Publication.tipo_documento == type_filter)

    # Apply global search
    if search:
        search_filter = or_(
            models.Publication.titulo.ilike(f"%{search}%"),
            models.Publication.autor.ilike(f"%{search}%"),
            models.Publication.orientador.ilike(f"%{search}%"),
            models.Publication.resumo.ilike(f"%{search}%"),
            models.Publication.palavras_chave.ilike(f"%{search}%"),
        )
        query = query.filter(search_filter)

    # Apply filters
    if filters:
        # Specific ID filter
        if filters.get("id"):
            try:
                query = query.filter(models.Publication.id == int(filters["id"]))
            except ValueError:
                pass  # Ignore if not a valid integer

        # List of IDs filter
        if filters.get("ids") and isinstance(filters.get("ids"), list):
            query = query.filter(models.Publication.id.in_(filters["ids"]))

        # Universidade filter - requires join with PPG and University
        if filters.get("universidade"):
            query = query.join(models.Publication.ppg).join(models.PPG.university)
            query = query.filter(
                models.University.name.ilike(f"%{filters['universidade']}%")
            )

        # Text filters using ilike (case-insensitive contains)
        if filters.get("titulo"):
            query = query.filter(
                models.Publication.titulo.ilike(f"%{filters['titulo']}%")
            )

        if filters.get("autor"):
            query = query.filter(
                models.Publication.autor.ilike(f"%{filters['autor']}%")
            )

        if filters.get("orientador"):
            query = query.filter(
                models.Publication.orientador.ilike(f"%{filters['orientador']}%")
            )

        if filters.get("coorientador"):
            query = query.filter(
                models.Publication.coorientador.ilike(f"%{filters['coorientador']}%")
            )

        if filters.get("resumo"):
            query = query.filter(
                models.Publication.resumo.ilike(f"%{filters['resumo']}%")
            )

        if filters.get("palavras_chave"):
            query = query.filter(
                models.Publication.palavras_chave.ilike(
                    f"%{filters['palavras_chave']}%"
                )
            )

        if filters.get("ano"):
            query = query.filter(models.Publication.ano == filters["ano"])

        if filters.get("status"):
            query = query.filter(
                models.Publication.status.ilike(f"%{filters['status']}%")
            )

        # PPG filter - requires join with PPG
        if filters.get("ppg"):
            query = query.join(models.Publication.ppg)
            query = query.filter(models.PPG.nome_programa.ilike(f"%{filters['ppg']}%"))

        # Sigla filter - requires join with PPG
        if filters.get("sigla"):
            query = query.join(models.Publication.ppg)
            query = query.filter(models.PPG.sigla.ilike(f"%{filters['sigla']}%"))

    total = query.count()

    # Sorting logic - handle related table fields
    sort_column = None
    if sort_by in ["universidade", "ppg", "sigla"]:
        query = query.join(models.Publication.ppg)
        if sort_by == "universidade":
            query = query.join(models.PPG.university)
            sort_column = models.University.name
        elif sort_by == "ppg":
            sort_column = models.PPG.nome_programa
        elif sort_by == "sigla":
            sort_column = models.PPG.sigla
    else:
        sort_column = getattr(models.Publication, sort_by, models.Publication.id)

    if order == "desc":
        query = query.order_by(sort_column.desc())
    else:
        query = query.order_by(sort_column.asc())

    if limit is not None:
        data = query.offset(skip).limit(limit).all()
    else:
        data = query.all()

    return {"data": data, "total": total}


def get_publication(db: Session, publication_id: int):
    return (
        db.query(models.Publication)
        .filter(models.Publication.id == publication_id)
        .first()
    )


def get_all_source_urls(db: Session):
    return [r.fonte_url for r in db.query(models.Publication.fonte_url).all()]


# Returns URLs that have the 'referencia' field populated (not null)
def get_completed_source_urls(db: Session):
    return [
        r.fonte_url
        for r in db.query(models.Publication.fonte_url)
        .filter(models.Publication.referencia.isnot(None))
        .all()
    ]


def get_all_publication_titles(db: Session):
    """Retorna uma lista de todos os títulos de publicações no banco, normalizados."""
    return [
        r.titulo.strip().lower()
        for r in db.query(models.Publication.titulo)
        .filter(models.Publication.titulo.isnot(None))
        .all()
    ]


@stats_cached
def get_publication_stats(db: Session):
    """Totais globais (3× COUNT(*)). Cache em memória TTL 5 min — zero peso no DB."""
    total = db.query(models.Publication).count()
    teses = (
        db.query(models.Publication)
        .filter(models.Publication.tipo_documento == "Tese")
        .count()
    )
    dissertacoes = (
        db.query(models.Publication)
        .filter(models.Publication.tipo_documento == "Dissertação")
        .count()
    )
    return {"total": total, "teses": teses, "dissertacoes": dissertacoes}


def delete_publication(db: Session, publication_id: int):
    pub = (
        db.query(models.Publication)
        .filter(models.Publication.id == publication_id)
        .first()
    )
    if pub:
        db.delete(pub)
        db.commit()
        return True
    return False


@analytics_cached
def get_analytics_ppg_types(db: Session):
    from sqlalchemy import func

    # Group by PPG name and document type
    results = db.query(
        models.University.name,
        models.PPG.nome_programa,
        models.PPG.sigla,
        models.PPG.oferta,
        models.Publication.tipo_documento,
        func.count(models.Publication.id).label('count')
    ).join(models.Publication, models.PPG.id == models.Publication.ppg_id)\
     .join(models.University, models.PPG.university_id == models.University.id)\
     .group_by(models.University.name, models.PPG.nome_programa, models.PPG.sigla, models.PPG.oferta, models.Publication.tipo_documento).all()

    # Format into dict: {(uni_name, ppg_name): {"Mestrado": X, "Doutorado": Y, "Universidade": Z, "PPG": ppg_name, "Sigla": sigla, "oferta": oferta}}
    data = {}
    for uni_name, ppg_name, sigla, oferta, tipo, count in results:
        key = (uni_name, ppg_name)
        if key not in data:
            label = f"{uni_name}/{sigla}" if sigla else uni_name
            data[key] = {"Mestrado": 0, "Doutorado": 0, "Universidade": uni_name, "PPG": ppg_name, "Sigla": sigla, "label": label, "oferta": oferta}
        # Normalize types
        t = (tipo or "").lower()
        if "disserta" in t or "mestrado" in t:
            data[key]["Mestrado"] += count
        elif "tese" in t or "doutorado" in t:
            data[key]["Doutorado"] += count

    # Convert to list format
    return [
        {
            "universidade": v["Universidade"],
            "ppg": v["PPG"],
            "sigla": v["Sigla"],
            "label": v["label"],
            "mestrado": v["Mestrado"],
            "doutorado": v["Doutorado"],
            "total": v["Mestrado"] + v["Doutorado"],
            "oferta": v["oferta"]
        } for v in data.values()
    ]


@analytics_cached
def get_analytics_ppg_years(db: Session):
    from sqlalchemy import func

    results = (
        db.query(
            models.University.name,
            models.PPG.nome_programa,
            models.PPG.sigla,
            models.PPG.ano_criacao,
            models.Publication.ano,
            models.Publication.tipo_documento,
            func.count(models.Publication.id).label("count"),
        )
        .join(models.Publication, models.PPG.id == models.Publication.ppg_id)
        .join(models.University, models.PPG.university_id == models.University.id)
        .filter(models.Publication.ano.isnot(None))
        .group_by(
            models.University.name,
            models.PPG.nome_programa,
            models.PPG.sigla,
            models.PPG.ano_criacao,
            models.Publication.ano,
            models.Publication.tipo_documento,
        )
        .order_by(
            models.University.name,
            models.PPG.nome_programa,
            models.PPG.sigla,
            models.PPG.ano_criacao,
            models.Publication.ano,
        )
        .all()
    )

    data = {}
    for uni_name, ppg_name, sigla, ano_criacao, ano, tipo, count in results:
        key = (uni_name, ppg_name)
        if key not in data:
            label = f"{uni_name}/{sigla}" if sigla else uni_name
            data[key] = {
                "anos": {},
                "Universidade": uni_name,
                "PPG": ppg_name,
                "Sigla": sigla,
                "label": label,
                "ano_criacao": ano_criacao,
            }

        ano_int = int(ano)
        if ano_int not in data[key]["anos"]:
            data[key]["anos"][ano_int] = {"total": 0, "mestrado": 0, "doutorado": 0}

        data[key]["anos"][ano_int]["total"] += count

        t = (tipo or "").lower()
        if "disserta" in t or "mestrado" in t:
            data[key]["anos"][ano_int]["mestrado"] += count
        elif "tese" in t or "doutorado" in t:
            data[key]["anos"][ano_int]["doutorado"] += count

    return [
        {
            "universidade": v["Universidade"],
            "ppg": v["PPG"],
            "sigla": v["Sigla"],
            "label": v["label"],
            "ano_criacao": v["ano_criacao"],
            "anos": v["anos"],
        }
        for v in data.values()
    ]


@analytics_cached
def get_analytics_ppg_missing(db: Session):
    from sqlalchemy import func, case

    # Check if string is null, entirely whitespace, 'n/a', etc.
    resumo_vazio = (
        (models.Publication.resumo == None)
        | (models.Publication.resumo == "")
        | (models.Publication.resumo == "N/A")
        | (models.Publication.resumo == "n/a")
    )
    palavras_vazio = (
        (models.Publication.palavras_chave == None)
        | (models.Publication.palavras_chave == "")
        | (models.Publication.palavras_chave == "N/A")
        | (models.Publication.palavras_chave == "n/a")
    )
    pdf_vazio = (
        (models.Publication.link_pdf == None)
        | (models.Publication.link_pdf == "")
        | (models.Publication.link_pdf == "N/A")
        | (models.Publication.link_pdf == "n/a")
        | (
            models.Publication.id.in_(
                [258, 323, 447, 673, 778, 867, 1799, 1912, 1913, 1916]
            )
        )
    )

    resumo_nulo = case((resumo_vazio, 1), else_=0)
    palavras_nulas = case((palavras_vazio, 1), else_=0)
    tipo_documento_nulo = case(
        (
            (models.Publication.tipo_documento == None)
            | (models.Publication.tipo_documento == "")
            | (models.Publication.tipo_documento == "N/A")
            | (models.Publication.tipo_documento == "n/a"),
            1,
        ),
        else_=0,
    )
    autor_nulo = case(
        (
            (models.Publication.autor == None)
            | (models.Publication.autor == "")
            | (models.Publication.autor == "N/A")
            | (models.Publication.autor == "n/a"),
            1,
        ),
        else_=0,
    )
    titulo_nulo = case(
        (
            (models.Publication.titulo == None)
            | (models.Publication.titulo == "")
            | (models.Publication.titulo == "N/A")
            | (models.Publication.titulo == "n/a"),
            1,
        ),
        else_=0,
    )
    orientador_nulo = case(
        (
            (models.Publication.orientador == None)
            | (models.Publication.orientador == "")
            | (models.Publication.orientador == "N/A")
            | (models.Publication.orientador == "n/a"),
            1,
        ),
        else_=0,
    )
    coorientador_nulo = case(
        (
            (models.Publication.coorientador == None)
            | (models.Publication.coorientador == "")
            | (models.Publication.coorientador == "N/A")
            | (models.Publication.coorientador == "n/a"),
            1,
        ),
        else_=0,
    )
    referencia_nula = case(
        (
            (models.Publication.referencia == None)
            | (models.Publication.referencia == "")
            | (models.Publication.referencia == "N/A")
            | (models.Publication.referencia == "n/a"),
            1,
        ),
        else_=0,
    )
    assuntos_nulos = case(
        (
            (models.Publication.assuntos == None)
            | (models.Publication.assuntos == "")
            | (models.Publication.assuntos == "N/A")
            | (models.Publication.assuntos == "n/a"),
            1,
        ),
        else_=0,
    )
    link_pdf_nulo = case((pdf_vazio, 1), else_=0)
    ano_nulo = case(((models.Publication.ano == None), 1), else_=0)

    # Informação Completa: Possui Resumo E Palavras E PDF simultaneamente
    informacao_completa = case(
        (~resumo_vazio & ~palavras_vazio & ~pdf_vazio, 1), else_=0
    )

    results = (
        db.query(
            models.University.name,
            models.PPG.nome_programa,
            models.PPG.sigla,
            func.count(models.Publication.id).label("total_pubs"),
            func.sum(informacao_completa).label("completas"),
            func.sum(resumo_nulo).label("falta_resumo"),
            func.sum(palavras_nulas).label("falta_palavras_chave"),
            func.sum(tipo_documento_nulo).label("falta_tipo_documento"),
            func.sum(autor_nulo).label("falta_autor"),
            func.sum(titulo_nulo).label("falta_titulo"),
            func.sum(orientador_nulo).label("falta_orientador"),
            func.sum(coorientador_nulo).label("falta_coorientador"),
            func.sum(referencia_nula).label("falta_referencia"),
            func.sum(link_pdf_nulo).label("falta_link_pdf"),
            func.sum(ano_nulo).label("falta_ano"),
            func.sum(assuntos_nulos).label("falta_assuntos"),
        )
        .join(models.Publication, models.PPG.id == models.Publication.ppg_id)
        .join(models.University, models.PPG.university_id == models.University.id)
        .group_by(models.University.name, models.PPG.nome_programa, models.PPG.sigla)
        .all()
    )

    return [
        {
            "universidade": r[0],
            "ppg": r[1],
            "sigla": r[2],
            "total": r[3],
            "completas": int(r[4] or 0),
            "falta_resumo": int(r[5] or 0),
            "falta_palavras_chave": int(r[6] or 0),
            "falta_tipo_documento": int(r[7] or 0),
            "falta_autor": int(r[8] or 0),
            "falta_titulo": int(r[9] or 0),
            "falta_orientador": int(r[10] or 0),
            "falta_coorientador": int(r[11] or 0),
            "falta_referencia": int(r[12] or 0),
            "falta_link_pdf": int(r[13] or 0),
            "falta_ano": int(r[14] or 0),
            "falta_assuntos": int(r[15] or 0),
        }
        for r in results
    ]


@analytics_cached
def get_analytics_keywords(db: Session, limit: int = 50):
    import re

    # Fetch all non-null keywords
    publications = (
        db.query(models.Publication.palavras_chave)
        .filter(
            models.Publication.palavras_chave.isnot(None),
            models.Publication.palavras_chave != "",
            models.Publication.palavras_chave != "N/A",
            models.Publication.palavras_chave != "n/a",
        )
        .all()
    )

    keyword_counts = {}

    for (keywords_str,) in publications:
        if keywords_str:
            # Split only by semicolon
            keywords = re.split(r";\s*", keywords_str)
            for kw in keywords:
                # Aplica normalização avançada (singular, ordem, typos)
                normalized = normalizer.normalize(kw)
                if normalized and len(normalized) > 2:
                    keyword_counts[normalized] = keyword_counts.get(normalized, 0) + 1

    # Sort descending and limit
    sorted_keywords = sorted(keyword_counts.items(), key=lambda x: x[1], reverse=True)

    # Se o limite for 0 ou menor, retorna tudo (para sugestões completas)
    if limit > 0:
        subset = sorted_keywords[:limit]
    else:
        subset = sorted_keywords

    return {
        "total": len(keyword_counts),
        "total_occurrences": sum(keyword_counts.values()),
        "total_publications": len(publications),
        "keywords": [
            {"palavra": normalizer.format_display(k), "frequencia": v}
            for k, v in subset
        ],
    }


@analytics_cached
def get_analytics_keywords_by_ppg(db: Session):
    from sqlalchemy import func
    import re
    from collections import Counter

    # Group keywords and count publications by PPG AND Year
    ppg_data = {}
    for uni_name, ppg_name, sigla, kw_str, year in (
        db.query(
            models.University.name,
            models.PPG.nome_programa,
            models.PPG.sigla,
            models.Publication.palavras_chave,
            models.Publication.ano,
        )
        .join(models.Publication, models.PPG.id == models.Publication.ppg_id)
        .join(models.University, models.PPG.university_id == models.University.id)
        .all()
    ):
        key = (uni_name, ppg_name, sigla)
        if key not in ppg_data:
            ppg_data[key] = {
                "Geral": {"total_pubs": 0, "keywords": Counter()},
                "years": {},
            }

        # Add to General
        ppg_data[key]["Geral"]["total_pubs"] += 1

        # Add to specific year if available
        if year:
            if year not in ppg_data[key]["years"]:
                ppg_data[key]["years"][year] = {"total_pubs": 0, "keywords": Counter()}
            ppg_data[key]["years"][year]["total_pubs"] += 1

        if kw_str and kw_str not in ["N/A", "n/a", ""]:
            keywords = re.split(r";\s*", kw_str)
            for kw in keywords:
                # Aplica normalização avançada
                normalized = normalizer.normalize(kw)
                if normalized and len(normalized) > 2:
                    # Add to General
                    ppg_data[key]["Geral"]["keywords"][normalized] += 1
                    # Add to specific year
                    if year:
                        ppg_data[key]["years"][year]["keywords"][normalized] += 1

    # Exclusividade: em quantos PPGs distintos cada palavra normalizada aparece
    ppgs_per_keyword = Counter()
    for stats in ppg_data.values():
        ppgs_per_keyword.update(stats["Geral"]["keywords"].keys())
    system_distinct = len(ppgs_per_keyword)

    # Format result
    result = []
    for (uni_name, ppg_name, sigla), stats in ppg_data.items():
        label = f"{uni_name}/{sigla}" if sigla else f"{uni_name}/{ppg_name}"

        distinct_keywords = len(stats["Geral"]["keywords"])
        unique_keywords = sum(
            1 for kw in stats["Geral"]["keywords"] if ppgs_per_keyword[kw] == 1
        )

        # Calculate total keywords
        total_keywords_all = sum(stats["Geral"]["keywords"].values())

        # Format general top keywords
        general_top = [
            {"palavra": normalizer.format_display(k), "frequencia": v}
            for k, v in stats["Geral"]["keywords"].most_common(50)
        ]

        # Format years breakdown
        years_breakdown = {}
        for year, year_stats in stats["years"].items():
            years_breakdown[str(year)] = {
                "total_publications": year_stats["total_pubs"],
                "total_keywords": sum(year_stats["keywords"].values()),
                "top_keywords": [
                    {"palavra": normalizer.format_display(k), "frequencia": v}
                    for k, v in year_stats["keywords"].most_common(50)
                ],
            }

        result.append(
            {
                "universidade": uni_name,
                "ppg": ppg_name,
                "sigla": sigla,
                "label": label,
                "total_publications": stats["Geral"]["total_pubs"],
                "total_keywords": total_keywords_all,
                "distinct_keywords": distinct_keywords,
                "unique_keywords": unique_keywords,
                "unique_pct": round(100 * unique_keywords / distinct_keywords, 2)
                if distinct_keywords
                else 0,
                "system_distinct_keywords": system_distinct,
                "system_unique_pct": round(100 * unique_keywords / system_distinct, 2)
                if system_distinct
                else 0,
                "years_data": {
                    "Geral": {
                        "total_publications": stats["Geral"]["total_pubs"],
                        "total_keywords": total_keywords_all,
                        "top_keywords": general_top,
                    },
                    **years_breakdown,
                },
            }
        )

    return sorted(result, key=lambda x: x["total_publications"], reverse=True)


@analytics_cached
def get_analytics_keywords_by_year(db: Session):
    import re
    from collections import Counter

    # Fetch all publications with year and keywords
    publications = (
        db.query(models.Publication.ano, models.Publication.palavras_chave)
        .filter(models.Publication.ano.isnot(None))
        .all()
    )

    # Group keywords and count publications by year
    year_data = {}
    for year, kw_str in publications:
        if year not in year_data:
            year_data[year] = {"total_pubs": 0, "keywords": Counter()}

        year_data[year]["total_pubs"] += 1

        if kw_str and kw_str not in ["N/A", "n/a", ""]:
            # Separador estrito ; solicitado
            keywords = [k.strip() for k in kw_str.split(";") if k.strip()]
            for kw in keywords:
                # Aplica normalização avançada
                normalized = normalizer.normalize(kw)
                if normalized and len(normalized) > 2:
                    year_data[year]["keywords"][normalized] += 1

    # Format result
    result = []
    for year, stats in year_data.items():
        # Get top 50 keywords WITH counts (expanded limit)
        # Aplicamos format_display apenas para a saída visual
        top_kws = [
            {"palavra": normalizer.format_display(k), "frequencia": v}
            for k, v in stats["keywords"].most_common(50)
        ]

        result.append(
            {
                "year": year,
                "top_keywords": top_kws,
                "total_publications": stats["total_pubs"],
                "total_keywords": sum(stats["keywords"].values()),
            }
        )

    # Sort by year descending for the table
    return sorted(result, key=lambda x: x["year"], reverse=True)


@analytics_cached
def get_analytics_keywords_by_grade(db: Session, year: Optional[int] = None):
    import re
    from collections import Counter

    # Initialize data for grades 3 to 7
    grade_data = {str(i): {"total_pubs": 0, "keywords": Counter()} for i in range(3, 8)}

    # Fetch publications with their PPG grade
    query = db.query(models.PPG.nota_capes, models.Publication.palavras_chave).join(
        models.Publication, models.PPG.id == models.Publication.ppg_id
    )

    if year:
        query = query.filter(models.Publication.ano == year)

    results = query.all()

    for nota, kw_str in results:
        # Normalize grade - some might be numbers, some strings
        if not nota:
            continue

        cleaned_nota = str(nota).strip()
        if cleaned_nota not in grade_data:
            # We only care about 3-7 as per objective, but let's handle unexpected
            continue

        grade_data[cleaned_nota]["total_pubs"] += 1

        if kw_str and kw_str not in ["N/A", "n/a", ""]:
            keywords = [k.strip() for k in kw_str.split(";") if k.strip()]
            for kw in keywords:
                # Aplica normalização avançada
                normalized = normalizer.normalize(kw)
                if normalized and len(normalized) > 2:
                    grade_data[cleaned_nota]["keywords"][normalized] += 1

    # Format result
    result = []
    for grade in sorted(grade_data.keys()):
        stats = grade_data[grade]
        top_kws = [
            {"palavra": normalizer.format_display(k), "frequencia": v}
            for k, v in stats["keywords"].most_common(50)
        ]

        result.append(
            {
                "nota": grade,
                "top_keywords": top_kws,
                "total_publications": stats["total_pubs"],
                "total_keywords": sum(stats["keywords"].values()),
            }
        )

    return result


@analytics_cached
def get_analytics_keywords_by_region(db: Session, year: Optional[int] = None):
    import re
    from collections import Counter

    # Initialize data for brazilian regions
    regions = ["NORTE", "NORDESTE", "CENTRO-OESTE", "SUDESTE", "SUL"]
    region_data = {r: {"total_pubs": 0, "keywords": Counter()} for r in regions}

    # Fetch publications with their University region
    query = (
        db.query(models.University.region, models.Publication.palavras_chave)
        .join(models.PPG, models.University.id == models.PPG.university_id)
        .join(models.Publication, models.PPG.id == models.Publication.ppg_id)
    )

    if year:
        query = query.filter(models.Publication.ano == year)

    results = query.all()

    for region, kw_str in results:
        if not region:
            continue

        region_upper = region.strip().upper()
        if region_upper not in region_data:
            continue

        region_data[region_upper]["total_pubs"] += 1

        if kw_str and kw_str not in ["N/A", "n/a", ""]:
            # Separador estrito ; solicitado
            keywords = [k.strip() for k in kw_str.split(";") if k.strip()]
            for kw in keywords:
                # Aplica normalização avançada
                normalized = normalizer.normalize(kw)
                if normalized and len(normalized) > 2:
                    region_data[region_upper]["keywords"][normalized] += 1

    # Format result
    result = []
    # Use the defined order for consistency
    for region in regions:
        stats = region_data[region]
        top_kws = [
            {"palavra": normalizer.format_display(k), "frequencia": v}
            for k, v in stats["keywords"].most_common(50)
        ]

        result.append(
            {
                "region": region,
                "top_keywords": top_kws,
                "total_publications": stats["total_pubs"],
                "total_keywords": sum(stats["keywords"].values()),
            }
        )

    return result


@analytics_cached
def get_analytics_sample(db: Session):
    import pandas as pd
    import os
    from sqlalchemy import func

    excel_path = EXCEL_PATH

    if not excel_path:
        print(
            "CRITICAL: EXCEL_PATH não configurado. Defina EXCEL_PATH no .env "
            "(ex.: EXCEL_PATH=Informações PPGs.xlsx local, /app/Informações PPGs.xlsx no Docker)"
        )
        return []

    if not os.path.exists(excel_path):
        print(
            f"CRITICAL: Excel não encontrado em EXCEL_PATH={excel_path}. "
            f"CWD={os.getcwd()} — verifique o bind mount e o valor no .env"
        )
        return []

    try:
        print(f"Loading sample from: {excel_path}")
        df_excel = pd.read_excel(excel_path)
        # Handle NaN values
        df_excel = df_excel.where(pd.notnull(df_excel), None)
        print(f"Successfully loaded {len(df_excel)} rows from sample.")
    except Exception as e:
        print(f"Error reading Excel at {excel_path}: {e}")
        return []

    # Get DB data with counts and details
    results = (
        db.query(
            models.University.name.label("universidade"),
            models.PPG.nome_programa.label("ppg"),
            models.PPG.sigla.label("sigla"),
            models.PPG.id.label("ppg_id"),
            models.PPG.nota_capes,
            models.PPG.ano_criacao,
            models.PPG.oferta,
            models.PPG.area_concentracao,
            models.PPG.linhas_pesquisa,
            models.PPG.nota_2021_2024,
            models.PPG.nota_2025_2028,
            models.University.region.label("regiao"),
            func.count(models.Publication.id).label("total_pubs"),
        )
        .join(models.PPG, models.University.id == models.PPG.university_id)
        .outerjoin(models.Publication, models.PPG.id == models.Publication.ppg_id)
        .group_by(
            models.University.name,
            models.PPG.nome_programa,
            models.PPG.sigla,
            models.PPG.id,
            models.PPG.nota_capes,
            models.PPG.ano_criacao,
            models.PPG.oferta,
            models.PPG.area_concentracao,
            models.PPG.linhas_pesquisa,
            models.PPG.nota_2021_2024,
            models.PPG.nota_2025_2028,
            models.University.region,
        )
        .all()
    )

    from sqlalchemy import or_

    db_data = []
    for r in results:
        teses = (
            db.query(models.Publication)
            .filter(
                models.Publication.ppg_id == r.ppg_id,
                models.Publication.tipo_documento.ilike("%tese%"),
            )
            .count()
        )
        dissertacoes = (
            db.query(models.Publication)
            .filter(
                models.Publication.ppg_id == r.ppg_id,
                models.Publication.tipo_documento.ilike("%disserta%"),
            )
            .count()
        )

        status_mapeamento = "nao_mapeado"
        if r.total_pubs > 0:
            mandatory_cols = [
                models.Publication.tipo_documento,
                models.Publication.autor,
                models.Publication.titulo,
                models.Publication.orientador,
                models.Publication.referencia,
                models.Publication.palavras_chave,
                models.Publication.ano,
                models.Publication.link_pdf,
                models.Publication.resumo,
                models.Publication.assuntos,
            ]

            incomplete_query = db.query(models.Publication).filter(
                models.Publication.ppg_id == r.ppg_id,
                or_(
                    *[
                        or_(col == None, col == "N/A", col == "n/a", col == "")
                        for col in mandatory_cols
                    ]
                ),
            )

            if incomplete_query.count() > 0:
                status_mapeamento = "incompleto"
            else:
                status_mapeamento = "mapeado"

        db_data.append(
            {
                "universidade": r.universidade,
                "ppg": r.ppg,
                "sigla": r.sigla,
                "ppg_id": r.ppg_id,
                "nota_capes": r.nota_capes,
                "ano_criacao": r.ano_criacao,
                "oferta": r.oferta,
                "area": r.area_concentracao,
                "linhas": r.linhas_pesquisa,
                "nota_2021_2024": r.nota_2021_2024,
                "nota_2025_2028": r.nota_2025_2028,
                "total_pubs": r.total_pubs,
                "teses": teses,
                "dissertacoes": dissertacoes,
                "status_mapeamento": status_mapeamento,
                "regiao": r.regiao,
            }
        )

    # Mapeamento de Notas 2025 fornecido pelo usuário (ajustado para os nomes no Excel)
    grades_2025_map = {
        (
            "UNIOESTE",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E AGRONEGÓCIO",
        ): "6",
        ("UNISC", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "6",
        ("UFRJ", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO URBANO E REGIONAL"): "5",
        ("UFRGS", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO URBANO E REGIONAL"): "5",
        ("UNIJUÍ", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
        ("FURB", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
        ("UFT", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
        (
            "UCAM",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO REGIONAL E GESTÃO DA CIDADE",
        ): "5",
        ("UTFPR", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "5",
        (
            "UNIFACS",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E URBANO",
        ): "4",
        (
            "UNITAU",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM GESTÃO E DESENVOLVIMENTO REGIONAL",
        ): "4",
        ("UNIVAP", "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO URBANO E REGIONAL"): "4",
        (
            "PUC GOIÁS",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E DIREITO À CIDADE",
        ): "4",
        ("UNC", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "4",
        ("UFRN", "PROGRAMA DE PÓS-GRADUAÇÃO EM ESTUDOS URBANOS E REGIONAIS"): "4",
        (
            "UNITAU",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO E DESENVOLVIMENTO REGIONAL",
        ): "4",
        ("FACCAT", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "4",
        ("UNIALFA", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "3",
        ("UEPB", "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL"): "3",
        (
            "UEMA",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO SOCIOESPACIAL E REGIONAL",
        ): "3",
        (
            "UEMS",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E DE SISTEMAS PRODUTIVOS",
        ): "3",
        (
            "UFF",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL, AMBIENTE E POLÍTICAS PÚBLICAS",
        ): "3",
        (
            "CEFET-RJ",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E SISTEMAS PRODUTIVOS",
        ): "3",
        (
            "UEMG",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM DESENVOLVIMENTO REGIONAL E MEIO AMBIENTE",
        ): "3",
        (
            "UNIFESSPA",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM PLANEJAMENTO E DESENVOLVIMENTO REGIONAL E URBANO NA AMAZÔNIA",
        ): "3",
        (
            "UFNT",
            "PROGRAMA DE PÓS-GRADUAÇÃO EM DEMANDAS POPULARES E DINÂMICAS REGIONAIS",
        ): "3",
    }

    excel_lookup = {}
    for _, row in df_excel.iterrows():
        u_name = str(row["IES2"]).strip().upper()
        p_name = str(row["Programa2"]).strip().upper()
        if u_name != "UFRGS-LITORAL NORTE":
            excel_lookup[(u_name, p_name)] = row

    final_sample = []

    # 1. Add DB items (supplementing with Excel data where necessary)
    for db_item in db_data:
        u_name = db_item["universidade"].strip().upper()
        p_name = db_item["ppg"].strip().upper()

        if u_name == "UFRGS-LITORAL NORTE":
            continue

        match_key = (u_name, p_name)

        excel_row = excel_lookup.pop(match_key, None)

        # Determine grades
        # Frontend Amostra.jsx usa 'nota_2025' para a coluna 'Nota 2021–2024' e 'nota_capes' para 'Nota 2025–2028'
        nota_2021_2024_val = db_item["nota_2021_2024"] or grades_2025_map.get(
            match_key, "-"
        )
        nota_2025_2028_val = db_item["nota_2025_2028"] or (
            excel_row["Nota Parcial 2025 (Avaliação Quadrienal CAPES)"]
            if excel_row is not None
            else "-"
        )

        item = {
            "universidade": db_item["universidade"],
            "ppg": db_item["ppg"],
            "sigla": db_item["sigla"]
            or (excel_row["Sigla2"] if excel_row is not None else None),
            "nota_capes": nota_2025_2028_val,
            "nota_2025": nota_2021_2024_val,
            "ano_criacao": db_item["ano_criacao"]
            or (excel_row["Ano de Criação"] if excel_row is not None else None),
            "oferta": db_item["oferta"]
            or (excel_row["Oferta"] if excel_row is not None else None),
            "area": db_item["area"]
            or (excel_row["Área de Concentração"] if excel_row is not None else None),
            "linhas": db_item["linhas"]
            or (excel_row["Linhas de Pesquisa"] if excel_row is not None else None),
            "fonte": excel_row["Fonte"] if excel_row is not None else None,
            "no_banco": excel_row is not None,
            "status_mapeamento": db_item["status_mapeamento"],
            "total_pubs": db_item["total_pubs"],
            "teses": db_item["teses"],
            "dissertacoes": db_item["dissertacoes"],
            "regiao": db_item.get("regiao"),
        }
        final_sample.append(item)

    # 2. Add remaining Excel items (those not in DB)
    for match_key, row in excel_lookup.items():
        nota_2021_2024_val = grades_2025_map.get(match_key, "-")
        nota_2025_2028_val = row["Nota Parcial 2025 (Avaliação Quadrienal CAPES)"]
        item = {
            "universidade": row["IES2"],
            "ppg": row["Programa2"],
            "sigla": row["Sigla2"],
            "nota_capes": nota_2025_2028_val,
            "nota_2025": nota_2021_2024_val,
            "ano_criacao": row["Ano de Criação"],
            "oferta": row["Oferta"],
            "area": row["Área de Concentração"],
            "linhas": row["Linhas de Pesquisa"],
            "fonte": row["Fonte"],
            "no_banco": False,
            "status_mapeamento": "nao_mapeado",
            "total_pubs": 0,
            "teses": 0,
            "dissertacoes": 0,
        }
        final_sample.append(item)

    return final_sample


@analytics_cached
def get_capes_stats(db: Session):
    from sqlalchemy import func

    def count_by_period(column):
        results = db.query(column, func.count(models.PPG.id)).group_by(column).all()
        # Create a dict with scores 3-7 (standard CAPES)
        counts = {str(i): 0 for i in range(1, 8)}
        for score, count in results:
            if score and str(score) in counts:
                counts[str(score)] = count
        return counts

    return {
        "2021_2024": count_by_period(models.PPG.nota_2021_2024),
        "2025_2028": count_by_period(models.PPG.nota_2025_2028),
    }


@analytics_cached
def get_programs_by_grade(db: Session, grade: str, period: str):
    column = (
        models.PPG.nota_2021_2024
        if period == "2021_2024"
        else models.PPG.nota_2025_2028
    )

    results = (
        db.query(
            models.University.name.label("universidade"),
            models.University.acronym,
            models.PPG.nome_programa,
            models.PPG.sigla,
        )
        .join(models.University, models.PPG.university_id == models.University.id)
        .filter(column == grade)
        .all()
    )

    return [
        {
            "universidade": r.universidade,
            "sigla_ies": r.acronym,
            "programa": r.nome_programa,
            "sigla_ppg": r.sigla,
        }
        for r in results
    ]


@analytics_cached
def get_analysis_tracking_stats(db: Session):
    # IDs a serem ignorados na análise de citações/PDF conforme solicitação do usuário
    ignored_pdf_ids = [258, 323, 447, 673, 778, 867, 1799, 1912, 1913, 1916]

    total_collected = db.query(models.Publication.id).count()

    # Publicações com palavras-chave preenchidas (considerando nulo, vazio e N/A)
    keywords_count = (
        db.query(models.Publication.id)
        .filter(
            models.Publication.palavras_chave.isnot(None),
            models.Publication.palavras_chave != "",
            models.Publication.palavras_chave.notin_(["N/A", "n/a", "N/a"]),
        )
        .count()
    )

    # Publicações com resumo preenchido
    abstracts_count = (
        db.query(models.Publication.id)
        .filter(
            models.Publication.resumo.isnot(None),
            models.Publication.resumo != "",
            models.Publication.resumo.notin_(["N/A", "n/a", "N/a"]),
        )
        .count()
    )

    # Publicações com PDF disponível e não ignoradas
    pdf_count = (
        db.query(models.Publication.id)
        .filter(
            models.Publication.link_pdf.isnot(None),
            models.Publication.link_pdf != "",
            models.Publication.link_pdf.notin_(["N/A", "n/a", "N/a"]),
            ~models.Publication.id.in_(ignored_pdf_ids),
        )
        .count()
    )

    return {
        "total_collected": total_collected,
        "keywords_analysis": keywords_count,
        "abstracts_analysis": abstracts_count,
        "citations_analysis": pdf_count,
    }


@analytics_cached
def get_analytics_keyword_evolution(db: Session, keywords: list[str]):
    import re

    # Map lowercase version to the original string provided by the frontend
    # This ensures the frontend finds the data using the exact keys it sent
    req_map = {}
    for k in keywords:
        clean = k.strip()
        if clean:
            lower = clean.lower()
            if lower not in req_map:
                req_map[lower] = clean

    req_keywords = set(req_map.keys())

    if not req_keywords:
        return []

    # Fetch publications with year, grade, region and keywords
    results = (
        db.query(
            models.Publication.ano,
            models.PPG.nota_capes,
            models.University.region,
            models.Publication.palavras_chave,
        )
        .join(models.Publication, models.PPG.id == models.Publication.ppg_id)
        .join(models.University, models.PPG.university_id == models.University.id)
        .filter(
            models.Publication.ano.isnot(None),
            models.Publication.palavras_chave.isnot(None),
        )
        .all()
    )

    evolution_data = {}
    # Trabalhos por ano com pelo menos uma das palavras pedidas (cada trabalho conta 1x, ao contrário da soma por palavra)
    any_by_year = {}

    # Regiões padrão para inicialização
    all_regions = ["NORTE", "NORDESTE", "CENTRO-OESTE", "SUDESTE", "SUL"]

    for ano, nota, region, kw_str in results:
        if not ano:
            continue

        try:
            ano_int = int(ano)
        except ValueError:
            continue

        if ano_int not in evolution_data:
            evolution_data[ano_int] = {
                req_map[kw]: {
                    "total": 0,
                    "grades": {str(g): 0 for g in range(3, 8)},
                    "regions": {r: 0 for r in all_regions},
                }
                for kw in req_keywords
            }

        nota_str = str(nota).strip() if nota else "N/A"
        region_str = str(region).strip().upper() if region else "OUTROS"

        # Split keywords only by semicolon
        if kw_str and kw_str not in ["N/A", "n/a", ""]:
            # Separador estrito ; solicitado
            pub_kws = {normalizer.normalize(k) for k in kw_str.split(";") if k.strip()}
            if pub_kws & req_keywords:
                any_by_year[ano_int] = any_by_year.get(ano_int, 0) + 1
            for normalized in pub_kws:
                if normalized in req_keywords:
                    # Found a match!
                    display_name = req_map[normalized]
                    evolution_data[ano_int][display_name]["total"] += 1

                    if nota_str in ["3", "4", "5", "6", "7"]:
                        evolution_data[ano_int][display_name]["grades"][nota_str] += 1

                    if region_str in all_regions:
                        evolution_data[ano_int][display_name]["regions"][
                            region_str
                        ] += 1

    # Format result for the API
    result = []
    sorted_years = sorted(evolution_data.keys())

    if sorted_years:
        min_year = sorted_years[0]
        # Adiciona ano anterior com 0 para iniciar o gráfico na origem
        result.append(
            {
                "year": min_year - 1,
                "any": 0,
                "keywords": {
                    display_name: {
                        "total": 0,
                        "grades": {str(g): 0 for g in range(3, 8)},
                        "regions": {r: 0 for r in all_regions},
                    }
                    for display_name in req_map.values()
                },
            }
        )

    for ano in sorted_years:
        # Only include years where at least one keyword appeared
        total_in_year = sum(
            kw_data["total"] for kw_data in evolution_data[ano].values()
        )
        if total_in_year > 0:
            result.append(
                {
                    "year": ano,
                    "any": any_by_year.get(ano, 0),
                    "keywords": evolution_data[ano],
                }
            )

    return result


@analytics_cached
def get_analytics_publications_by_year(db: Session):
    """Trabalhos por ano com palavras-chave preenchidas (denominador do % da evolução temporal).

    Usa os mesmos joins/filtros de get_analytics_keyword_evolution, para que
    numerador (trabalhos com o termo) e denominador sejam do mesmo universo.
    """
    from sqlalchemy import func

    rows = (
        db.query(models.Publication.ano, func.count(models.Publication.id))
        .join(models.PPG, models.PPG.id == models.Publication.ppg_id)
        .join(models.University, models.PPG.university_id == models.University.id)
        .filter(
            models.Publication.ano.isnot(None),
            models.Publication.palavras_chave.isnot(None),
            func.trim(models.Publication.palavras_chave) != "",
            func.upper(func.trim(models.Publication.palavras_chave)) != "N/A",
        )
        .group_by(models.Publication.ano)
        .order_by(models.Publication.ano)
        .all()
    )
    return [{"year": int(ano), "total": total} for ano, total in rows]


@analytics_cached
def get_analytics_stats_by_grade(db: Session):
    from sqlalchemy import func, case

    grades = ["3", "4", "5", "6", "7"]
    final_stats = []

    for grade in grades:
        # Busca contagem de teses e dissertações para PPGs com esta nota específica
        # Usamos nota_2025_2028 como referência solicitada pelo usuário
        res = (
            db.query(
                func.sum(
                    case(
                        ((models.Publication.tipo_documento.ilike("%disserta%")), 1),
                        else_=0,
                    )
                ).label("diss"),
                func.sum(
                    case(
                        ((models.Publication.tipo_documento.ilike("%tese%")), 1),
                        else_=0,
                    )
                ).label("tes"),
            )
            .join(models.PPG, models.Publication.ppg_id == models.PPG.id)
            .filter(models.PPG.nota_2025_2028 == grade)
            .first()
        )

        final_stats.append(
            {
                "nota": f"Nota {grade}",
                "dissertacoes": int(res.diss or 0),
                "teses": int(res.tes or 0),
            }
        )

    return sorted(final_stats, key=lambda x: x["nota"], reverse=True)


@analytics_cached
def get_analytics_stats_by_region(db: Session):
    from sqlalchemy import func, case

    regions = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]
    final_stats = []

    for r in regions:
        # Conta PPGs nesta região
        ppg_count = (
            db.query(models.PPG)
            .join(models.University, models.PPG.university_id == models.University.id)
            .filter(models.University.region.ilike(f"%{r}%"))
            .count()
        )

        # Busca contagem de teses e dissertações para PPGs vinculados a universidades desta região
        res = (
            db.query(
                func.sum(
                    case(
                        ((models.Publication.tipo_documento.ilike("%disserta%")), 1),
                        else_=0,
                    )
                ).label("diss"),
                func.sum(
                    case(
                        ((models.Publication.tipo_documento.ilike("%tese%")), 1),
                        else_=0,
                    )
                ).label("tes"),
            )
            .join(models.PPG, models.Publication.ppg_id == models.PPG.id)
            .join(models.University, models.PPG.university_id == models.University.id)
            .filter(models.University.region.ilike(f"%{r}%"))
            .first()
        )

        final_stats.append(
            {
                "regiao": r,
                "ppgs": ppg_count,
                "dissertacoes": int(res.diss or 0),
                "teses": int(res.tes or 0),
            }
        )

    return final_stats


def get_custom_topic_analytics(db: Session, publication_ids: list[int]):
    """
    Retorna estatísticas isoladas apenas para a lista específica de publicações
    (O "Tópico Específico" criado pelo usuário).
    Suporta grandes volumes de dados via chunking (limite SQLite).
    """
    import re
    from collections import Counter
    from sqlalchemy import func

    if not publication_ids:
        return {
            "total": 0,
            "teses": 0,
            "dissertacoes": 0,
            "anos": [],
            "keywords": [],
            "ppgs": [],
            "universidades": [],
            "evolution_local": [],
            "evolution_global": [],
        }

    # Helper para fatiar IDs (limite 999 do SQLite)
    def chunks(lst, n):
        for i in range(0, len(lst), n):
            yield lst[i : i + n]

    # 1. Estatísticas Básicas e Timeline (Anos)
    total = len(publication_ids)
    teses = 0
    diss = 0
    anos_counter = Counter()

    for chunk in chunks(publication_ids, 900):
        # Tipo Documento
        teses += (
            db.query(models.Publication)
            .filter(
                models.Publication.id.in_(chunk),
                models.Publication.tipo_documento.ilike("%tese%"),
            )
            .count()
        )
        diss += (
            db.query(models.Publication)
            .filter(
                models.Publication.id.in_(chunk),
                models.Publication.tipo_documento.ilike("%disserta%"),
            )
            .count()
        )

        # Timeline
        anos_chunk = (
            db.query(models.Publication.ano, func.count(models.Publication.id))
            .filter(
                models.Publication.id.in_(chunk), models.Publication.ano.isnot(None)
            )
            .group_by(models.Publication.ano)
            .all()
        )
        for ano_val, count_val in anos_chunk:
            anos_counter[ano_val] += count_val

    anos_data = sorted(
        [{"ano": k, "quantidade": v} for k, v in anos_counter.items()],
        key=lambda x: x["ano"],
    )

    # 2. Universities (Top 10)
    unis_counter = Counter()
    for chunk in chunks(publication_ids, 900):
        unis_chunk = (
            db.query(models.University.name, func.count(models.Publication.id))
            .join(models.PPG, models.University.id == models.PPG.university_id)
            .join(models.Publication, models.PPG.id == models.Publication.ppg_id)
            .filter(models.Publication.id.in_(chunk))
            .group_by(models.University.name)
            .all()
        )
        for name, count in unis_chunk:
            unis_counter[name] += count

    unis_data = [{"nome": k, "quantidade": v} for k, v in unis_counter.most_common(10)]

    # 3. PPGs (Top 15) com Universidade no tooltip solicitado
    ppgs_counter = {}  # { (nome, sigla, universidade, sigla_uni): count }
    for chunk in chunks(publication_ids, 900):
        ppgs_chunk = (
            db.query(
                models.PPG.nome_programa,
                models.PPG.sigla,
                models.University.name,
                models.University.acronym,
                func.count(models.Publication.id),
            )
            .join(models.Publication, models.PPG.id == models.Publication.ppg_id)
            .join(models.University, models.PPG.university_id == models.University.id)
            .filter(models.Publication.id.in_(chunk))
            .group_by(
                models.PPG.nome_programa,
                models.PPG.sigla,
                models.University.name,
                models.University.acronym,
            )
            .all()
        )

        for nome, sigla, uni, sigla_uni, count in ppgs_chunk:
            key = (nome, sigla or "N/A", uni, sigla_uni or "N/A")
            ppgs_counter[key] = ppgs_counter.get(key, 0) + count

    # Converter para lista e pegar top 15
    sorted_ppgs = sorted(ppgs_counter.items(), key=lambda x: x[1], reverse=True)[:15]
    ppgs_data = [
        {
            "nome": k[0],
            "sigla": k[1],
            "universidade": k[2],
            "sigla_ies": k[3],
            "quantidade": v,
        }
        for k, v in sorted_ppgs
    ]

    # 4. Keywords Extraction + Timeline per Keyword (Local)
    kw_counter = Counter()
    kw_timeline_local = defaultdict(lambda: Counter())

    for chunk in chunks(publication_ids, 900):
        kw_chunk = (
            db.query(models.Publication.palavras_chave, models.Publication.ano)
            .filter(
                models.Publication.id.in_(chunk),
                models.Publication.palavras_chave.isnot(None),
            )
            .all()
        )
        for kw_str, ano in kw_chunk:
            keywords = [k.strip() for k in kw_str.split(";") if k.strip()]
            for kw in keywords:
                normalized = normalizer.normalize(kw)
                if normalized and len(normalized) > 2:
                    kw_counter[normalized] += 1
                    if ano:
                        kw_timeline_local[normalized][ano] += 1

    top_kws_list = [k for k, v in kw_counter.most_common(15)]
    top_keywords_data = [
        {"palavra": normalizer.format_display(k), "frequencia": v}
        for k, v in kw_counter.most_common(20)
    ]

    # Global Trend - Envia os nomes formatados para garantir que as chaves batam no front
    global_evolution = []
    if top_kws_list:
        formatted_top_kws = [normalizer.format_display(k) for k in top_kws_list]
        global_evolution = get_analytics_keyword_evolution(db, formatted_top_kws)

    # Local Evolution formatting
    local_evolution = []
    all_years = sorted(
        list(set(yr for kw in top_kws_list for yr in kw_timeline_local[kw].keys()))
    )

    if all_years:
        min_yr = all_years[0]
        # Adiciona ano anterior com 0 para iniciar o gráfico na origem
        origin_point = {"year": min_yr - 1}
        for kw in top_kws_list:
            display_name = normalizer.format_display(kw)
            origin_point[display_name] = 0
        local_evolution.append(origin_point)

    for yr in all_years:
        point = {"year": yr}
        for kw in top_kws_list:
            display_name = normalizer.format_display(kw)
            point[display_name] = kw_timeline_local[kw][yr]
        local_evolution.append(point)

    # 5. Thematic Mapping and Cohesion
    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np
    import json

    mapping_points = []
    vectors = []

    # Buscar embeddings das publicações selecionadas
    embeddings = (
        db.query(models.PublicationEmbedding)
        .options(joinedload(models.PublicationEmbedding.publication))
        .filter(models.PublicationEmbedding.publication_id.in_(publication_ids))
        .all()
    )

    # Vetores IA via Chroma (dual-read em batch) — coordenadas continuam no SQLite.
    try:
        from ..vectorstore import store as _vs

        _vec_map = _vs.resolve_vectors(
            db,
            dataset="completo",
            engine="ai",
            publication_ids=[e.publication_id for e in embeddings],
        )
    except Exception as e:
        print(f"[chroma] resolve falhou, usando legado: {e}")
        _vec_map = None

    for e in embeddings:
        coords = [0, 0, 0]
        if e.coordenadas_embeddings_ia:
            try:
                coords = json.loads(e.coordenadas_embeddings_ia)
            except:
                pass

        v = None
        if _vec_map is not None:
            v = _vec_map.get(e.publication_id)
        elif getattr(e, "embeddings_ia", None):
            try:
                v = json.loads(e.embeddings_ia)
            except:
                pass

        mapping_points.append(
            {
                "id": e.publication_id,
                "titulo": e.publication.titulo if e.publication else "N/A",
                "universidade": e.publication.ppg.university.name
                if e.publication and e.publication.ppg and e.publication.ppg.university
                else "N/A",
                "programa": e.publication.ppg.nome_programa
                if e.publication and e.publication.ppg
                else "N/A",
                "x": coords[0],
                "y": coords[1],
                "z": coords[2],
            }
        )
        if v:
            vectors.append(v)

    cohesion = 0
    links = []
    if len(vectors) > 1:
        X = np.array(vectors)
        sim_matrix = cosine_similarity(X)

        # Coesão Intra-cluster: média das similaridades do triângulo superior
        num_pairs = (len(vectors) * (len(vectors) - 1)) / 2
        cohesion = (
            float(np.triu(sim_matrix, 1).sum() / num_pairs) if num_pairs > 0 else 1.0
        )

        # Gerar links (arestas) para o gráfico 3D
        # Usamos um threshold de similaridade para não poluir o gráfico
        # E limitamos a quantidade de links para performance
        threshold = 0.85
        for i in range(len(vectors)):
            for j in range(i + 1, len(vectors)):
                if sim_matrix[i, j] >= threshold:
                    links.append(
                        {
                            "source_idx": i,
                            "target_idx": j,
                            "weight": float(sim_matrix[i, j]),
                        }
                    )

    return {
        "total": total,
        "teses": teses,
        "dissertacoes": diss,
        "anos": anos_data,
        "keywords": top_keywords_data,
        "ppgs": ppgs_data,
        "universidades": unis_data,
        "evolution_local": local_evolution,
        "evolution_global": global_evolution,
        "thematic_mapping": {
            "points": mapping_points,
            "links": links,
            "cohesion": cohesion,
        },
    }


# --- Batch Job CRUD ---


def create_batch_job(
    db: Session,
    job_type: str,
    openai_batch_id: str = None,
    model_used: str = None,
    request_count_total: int = 0,
    batch_file_path: str = None,
) -> models.BatchJob:
    job = models.BatchJob(
        openai_batch_id=openai_batch_id,
        job_type=job_type,
        status="in_progress",
        model_used=model_used,
        request_count_total=request_count_total,
        batch_file_path=batch_file_path,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def update_batch_job_status(
    db: Session,
    batch_job_id: int,
    status: str,
    request_count_completed: int = None,
    request_count_failed: int = None,
    error_message: str = None,
) -> models.BatchJob:
    job = db.query(models.BatchJob).filter(models.BatchJob.id == batch_job_id).first()
    if not job:
        return None
    job.status = status
    if request_count_completed is not None:
        job.request_count_completed = request_count_completed
    if request_count_failed is not None:
        job.request_count_failed = request_count_failed
    if error_message is not None:
        job.error_message = error_message
    if status in ("completed", "failed", "expired", "cancelled"):
        job.completed_at = datetime.utcnow()
    db.commit()
    db.refresh(job)
    return job


def get_batch_jobs(db: Session, limit: int = 20) -> list:
    return (
        db.query(models.BatchJob)
        .order_by(models.BatchJob.submitted_at.desc())
        .limit(limit)
        .all()
    )


# --- Citation Analytics & Network CRUD Functions ---


def get_citations_analytics_summary(
    db: Session,
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
) -> dict:
    """
    Retorna métricas estatísticas globais sobre as referências bibliográficas do acervo:
    - Distribuição, idade média e idade mediana das referências.
    - Proporção por tipo de publicação citada (Artigo, Livro, Tese, etc.).
    - Top universidades/instituições citadas.
    - Top autores mais citados.
    """
    from collections import Counter
    from sqlalchemy import func, or_
    from sqlalchemy.orm import joinedload

    # A unidade de análise é cada vínculo publicação citante → referência. Para
    # registros antigos sem vínculo N:M, ``publication_id`` continua como fallback.
    citing_publication_id = func.coalesce(
        models.publication_cited_references.c.publication_id,
        models.CitedReference.publication_id,
    )
    query = (
        db.query(models.CitedReference, models.Publication)
        .outerjoin(
            models.publication_cited_references,
            models.CitedReference.id
            == models.publication_cited_references.c.cited_reference_id,
        )
        .join(models.Publication, models.Publication.id == citing_publication_id)
        .options(
            joinedload(models.Publication.ppg).joinedload(models.PPG.university)
        )
    )

    if ppg or university or region:
        query = query.join(models.Publication.ppg).join(models.PPG.university)
    if ppg:
        query = query.filter(models.PPG.nome_programa.ilike(f"%{ppg}%"))
    if university:
        query = query.filter(
            or_(
                models.University.name.ilike(f"%{university}%"),
                models.University.acronym.ilike(f"%{university}%"),
            )
        )
    if region:
        query = query.filter(models.University.region.ilike(f"%{region}%"))
    if start_year:
        query = query.filter(models.Publication.ano >= start_year)
    if end_year:
        query = query.filter(models.Publication.ano <= end_year)

    events = query.all()

    total_refs = len(events)
    total_citing_publications = len({publication.id for _, publication in events})
    ages = []
    type_counter = Counter()
    uni_counter = Counter()
    ppg_age_values = {}

    for r, publication in events:
        pub_type = r.publication_type or "Outros"
        type_counter[pub_type] += 1

        if r.university and r.university.strip() and r.university != "N/A":
            uni_counter[r.university.strip()] += 1

        # Cálculo da idade da citação (Ano da tese - Ano da obra citada)
        if publication.ano and r.parsed_year:
            age = publication.ano - r.parsed_year
            if 0 <= age <= 100:  # Descarta valores inconsistentes de parsing
                ages.append(age)
                ppg_name = (
                    publication.ppg.nome_programa
                    if publication.ppg
                    else "Desconhecido"
                )
                if ppg_name not in ppg_age_values:
                    ppg_age_values[ppg_name] = []
                ppg_age_values[ppg_name].append(age)

    avg_age = round(float(sum(ages) / len(ages)), 2) if ages else 0.0
    if ages:
        ordered_ages = sorted(ages)
        middle = len(ordered_ages) // 2
        median_age = round(
            float(
                ordered_ages[middle]
                if len(ordered_ages) % 2
                else (ordered_ages[middle - 1] + ordered_ages[middle]) / 2
            ),
            2,
        )
    else:
        median_age = 0.0

    # Histograma da idade das citações (intervalos de 5 anos)
    age_bins = {
        "0-5 anos (Recente)": 0,
        "6-10 anos": 0,
        "11-15 anos": 0,
        "16-20 anos": 0,
        "21-30 anos": 0,
        "> 30 anos (Clássicos)": 0,
    }
    for a in ages:
        if a <= 5:
            age_bins["0-5 anos (Recente)"] += 1
        elif a <= 10:
            age_bins["6-10 anos"] += 1
        elif a <= 15:
            age_bins["11-15 anos"] += 1
        elif a <= 20:
            age_bins["16-20 anos"] += 1
        elif a <= 30:
            age_bins["21-30 anos"] += 1
        else:
            age_bins["> 30 anos (Clássicos)"] += 1

    ppg_reference_age = [
        {
            "ppg": ppg,
            "idade_media": round(float(sum(vals) / len(vals)), 2),
            "total_citacoes": len(vals),
        }
        for ppg, vals in ppg_age_values.items()
        if len(vals) >= 3
    ]
    ppg_reference_age.sort(key=lambda x: x["idade_media"])

    return {
        "total_references": total_refs,
        "total_citing_publications": total_citing_publications,
        "citation_age": {
            "average_age_years": avg_age,
            "median_age_years": median_age,
            "age_distribution": [
                {"faixa": k, "quantidade": v} for k, v in age_bins.items()
            ],
            "ppg_reference_age": ppg_reference_age,
        },
        "publication_types": [
            {"tipo": k, "quantidade": v}
            for k, v in type_counter.most_common()
        ],
        "top_cited_universities": [
            {"universidade": k, "quantidade": v}
            for k, v in uni_counter.most_common(10)
        ],
    }



# ---------------------------------------------------------------------------
# Uso do sistema (painel de Acessos — admin)
# ---------------------------------------------------------------------------

SEARCH_MODES = {"keyword", "semantic"}


def log_search(
    db: Session,
    query: str,
    user_id: Optional[int] = None,
    mode: Optional[str] = None,
    result_count: Optional[int] = None,
    filters: Optional[str] = None,
) -> Optional[models.SearchLog]:
    """Registra uma busca. Ignora termos com menos de 3 caracteres."""
    import json

    query = (query or "").strip()
    if len(query) < 3:
        return None

    if mode not in SEARCH_MODES:
        mode = None
    if result_count is not None and result_count < 0:
        result_count = None

    clean_filters = None
    if filters:
        try:
            parsed = json.loads(filters)
            if isinstance(parsed, dict):
                parsed = {k: v for k, v in parsed.items() if v not in (None, "")}
                clean_filters = json.dumps(parsed, ensure_ascii=False) if parsed else None
        except (TypeError, ValueError):
            clean_filters = None

    entry = models.SearchLog(
        query=query[:500],
        user_id=user_id,
        mode=mode,
        result_count=result_count,
        filters=clean_filters,
    )
    db.add(entry)
    db.commit()
    return entry


def get_usage_timeseries(db: Session, days: int = 30, now: Optional[datetime] = None) -> List[Dict]:
    """Contagem diária de buscas, visualizações de PDF, análises e logins dos últimos `days` dias.

    Retorna um item por dia (inclusive dias zerados), do mais antigo ao mais recente.
    Sessões e logins vêm de usage_events (sessões = abas distintas, com ou sem login).
    """
    from datetime import timedelta
    from sqlalchemy import func

    days = max(1, min(int(days), 365))
    today = (now or datetime.utcnow()).date()
    start_day = today - timedelta(days=days - 1)
    start_dt = datetime.combine(start_day, datetime.min.time())

    def per_day(column, count=None, *conds):
        day = func.date(column)
        rows = (
            db.query(day.label("day"), (count if count is not None else func.count()).label("n"))
            .filter(column >= start_dt, *conds)
            .group_by(day)
            .all()
        )
        return {str(r.day): r.n for r in rows}

    UE = models.UsageEvent
    searches = per_day(models.SearchLog.timestamp)
    views = per_day(models.AccessLog.timestamp)
    analyses = per_day(models.AnalysisLog.timestamp)
    sessions = per_day(UE.timestamp, func.count(func.distinct(UE.session_id)), UE.session_id.isnot(None))
    logins = per_day(UE.timestamp, None, UE.event == "login")

    series = []
    for i in range(days):
        d = (start_day + timedelta(days=i)).isoformat()
        series.append({
            "date": d,
            "sessoes": sessions.get(d, 0),
            "buscas": searches.get(d, 0),
            "visualizacoes": views.get(d, 0),
            "analises": analyses.get(d, 0),
            "logins": logins.get(d, 0),
        })
    return series


def get_zero_result_searches(db: Session, limit: int = 10) -> List[Dict]:
    """Termos buscados que voltaram sem nenhum resultado (lacunas do acervo)."""
    from sqlalchemy import func

    rows = (
        db.query(
            models.SearchLog.query,
            func.count(models.SearchLog.id).label("count"),
            func.max(models.SearchLog.timestamp).label("last"),
        )
        .filter(models.SearchLog.result_count == 0)
        .group_by(models.SearchLog.query)
        .order_by(func.count(models.SearchLog.id).desc(), func.max(models.SearchLog.timestamp).desc())
        .limit(limit)
        .all()
    )
    return [
        {"term": r.query, "count": r.count, "last": r.last.isoformat() if r.last else None}
        for r in rows
    ]


USAGE_EVENTS = {
    "analise", "analise_config", "busca", "abrir_pdf", "analise_customizada",
    "exportar", "salvar_publicacao", "login", "cadastro",
}
_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def log_event(
    db: Session,
    event: str,
    session_id: Optional[str] = None,
    user_id: Optional[int] = None,
    props: Optional[dict] = None,
) -> Optional[models.UsageEvent]:
    """Grava um evento de uso. Evento fora da lista é ignorado (retorna None).

    props aceita só valores escalares (até 10 chaves, strings cortadas em 100 caracteres).
    """
    import json

    if event not in USAGE_EVENTS:
        return None
    if not (isinstance(session_id, str) and _SESSION_ID_RE.match(session_id)):
        session_id = None

    clean = None
    if isinstance(props, dict):
        kept = {
            str(k)[:40]: (v[:100] if isinstance(v, str) else v)
            for k, v in list(props.items())[:10]
            if isinstance(v, (str, int, float, bool))
        }
        clean = json.dumps(kept, ensure_ascii=False) if kept else None

    entry = models.UsageEvent(event=event, session_id=session_id, user_id=user_id, props=clean)
    db.add(entry)
    db.commit()
    return entry


def _window_start(days: int, now: Optional[datetime]) -> datetime:
    from datetime import timedelta

    return (now or datetime.utcnow()) - timedelta(days=max(1, min(int(days), 365)))


def get_engagement_summary(db: Session, days: int = 30, now: Optional[datetime] = None) -> Dict:
    """Sessões (com e sem login), buscas que viraram PDF aberto e análises mais usadas."""
    import json

    start = _window_start(days, now)
    # shortcut: agrega em Python; trocar por SQL se o período passar de ~100k eventos.
    rows = (
        db.query(
            models.UsageEvent.event,
            models.UsageEvent.session_id,
            models.UsageEvent.user_id,
            models.UsageEvent.props,
        )
        .filter(models.UsageEvent.timestamp >= start)
        .order_by(models.UsageEvent.timestamp, models.UsageEvent.id)
        .all()
    )

    sessions: Dict[str, Dict[str, bool]] = {}
    aspects, engines, datasets = Counter(), Counter(), Counter()
    for r in rows:
        try:
            props = json.loads(r.props) if r.props else {}
        except ValueError:
            props = {}
        if r.event == "analise" and props.get("aspecto"):
            aspects[props["aspecto"]] += 1
        elif r.event == "analise_config":
            if props.get("motor"):
                engines[props["motor"]] += 1
            if props.get("dataset"):
                datasets[props["dataset"]] += 1

        if not r.session_id:
            continue
        s = sessions.setdefault(r.session_id, {"logged": False, "searched": False, "converted": False})
        if r.user_id:
            s["logged"] = True
        if r.event == "busca":
            s["searched"] = True
        elif r.event == "abrir_pdf" and s["searched"]:
            s["converted"] = True

    total = len(sessions)
    logged = sum(1 for s in sessions.values() if s["logged"])
    as_list = lambda c, key: [{key: k, "count": v} for k, v in c.most_common()]
    return {
        "days": days,
        "sessions": total,
        "logged_sessions": logged,
        "anonymous_sessions": total - logged,
        "search_sessions": sum(1 for s in sessions.values() if s["searched"]),
        "search_to_pdf_sessions": sum(1 for s in sessions.values() if s["converted"]),
        "analyses": as_list(aspects, "aspecto"),
        "engines": as_list(engines, "motor"),
        "datasets": as_list(datasets, "dataset"),
    }


def get_search_insights(db: Session, days: int = 30, now: Optional[datetime] = None) -> Dict:
    """Modo de busca, termos em alta (período atual × anterior), filtros e perfil de quem busca."""
    import json
    from sqlalchemy import func, case

    now = now or datetime.utcnow()
    start = _window_start(days, now)
    prev_start = start - (now - start)
    SL = models.SearchLog

    modes = (
        db.query(
            SL.mode,
            func.count(SL.id).label("count"),
            func.sum(case((SL.result_count == 0, 1), else_=0)).label("zero"),
        )
        .filter(SL.timestamp >= start)
        .group_by(SL.mode)
        .all()
    )

    term = func.lower(SL.query)
    current = dict(
        db.query(term, func.count(SL.id)).filter(SL.timestamp >= start).group_by(term).all()
    )
    previous = dict(
        db.query(term, func.count(SL.id))
        .filter(SL.timestamp >= prev_start, SL.timestamp < start)
        .group_by(term)
        .all()
    )
    trending = sorted(current.items(), key=lambda kv: (-(kv[1] - previous.get(kv[0], 0)), -kv[1], kv[0]))[:10]

    filter_counter = Counter()
    for (raw,) in db.query(SL.filters).filter(SL.timestamp >= start, SL.filters.isnot(None)).all():
        try:
            parsed = json.loads(raw)
        except ValueError:
            continue
        if isinstance(parsed, dict):
            for k, v in parsed.items():
                filter_counter[f"{k}: {v}"] += 1

    profile_rows = (
        db.query(models.User.ocupacao, term)
        .select_from(SL)
        .outerjoin(models.User, models.User.id == SL.user_id)
        .filter(SL.timestamp >= start)
        .all()
    )
    per_profile: Dict[str, Counter] = defaultdict(Counter)
    for ocupacao, q in profile_rows:
        per_profile[ocupacao or "Sem login"][q] += 1

    return {
        "days": days,
        "modes": [
            {"mode": r.mode or "desconhecido", "count": r.count, "zero": int(r.zero or 0)}
            for r in sorted(modes, key=lambda r: -r.count)
        ],
        "trending": [
            {"term": t, "count": c, "previous": previous.get(t, 0)} for t, c in trending
        ],
        "filters": [{"filter": k, "count": v} for k, v in filter_counter.most_common(10)],
        "by_profile": sorted(
            [
                {
                    "perfil": p,
                    "count": sum(c.values()),
                    "top_terms": [t for t, _ in c.most_common(3)],
                }
                for p, c in per_profile.items()
            ],
            key=lambda x: -x["count"],
        ),
    }


def get_collection_interest(
    db: Session, days: int = 30, now: Optional[datetime] = None, limit: int = 10
) -> Dict:
    """PPGs e universidades cujas publicações foram mais abertas, salvas e analisadas."""
    from sqlalchemy import func

    start = _window_start(days, now)
    sources = {
        "views": (models.AccessLog, models.AccessLog.timestamp),
        "saves": (models.SavedPublication, models.SavedPublication.saved_at),
        "analyses": (models.AnalysisLog, models.AnalysisLog.timestamp),
    }

    ppgs: Dict[int, Dict] = {}
    for key, (model, ts) in sources.items():
        rows = (
            db.query(
                models.PPG.id,
                models.PPG.nome_programa,
                models.University.name,
                models.University.acronym,
                func.count(model.id),
            )
            .select_from(model)
            .join(models.Publication, models.Publication.id == model.publication_id)
            .join(models.PPG, models.PPG.id == models.Publication.ppg_id)
            .join(models.University, models.University.id == models.PPG.university_id)
            .filter(ts >= start)
            .group_by(models.PPG.id, models.PPG.nome_programa, models.University.name, models.University.acronym)
            .all()
        )
        for ppg_id, nome, uni, sigla, n in rows:
            item = ppgs.setdefault(ppg_id, {
                "ppg": nome, "universidade": sigla or uni, "views": 0, "saves": 0, "analyses": 0,
            })
            item[key] = n

    unis: Dict[str, Dict] = {}
    for item in ppgs.values():
        u = unis.setdefault(item["universidade"], {"universidade": item["universidade"], "views": 0, "saves": 0, "analyses": 0})
        for key in sources:
            u[key] += item[key]

    def top(items):
        for it in items:
            it["total"] = it["views"] + it["saves"] + it["analyses"]
        # analysis_logs grava uma linha por publicação analisada (infla); só desempata.
        return sorted(items, key=lambda it: (-(it["views"] + it["saves"]), -it["analyses"]))[:limit]

    return {"days": days, "ppgs": top(list(ppgs.values())), "universities": top(list(unis.values()))}
