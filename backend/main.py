import threading
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, BackgroundTasks, HTTPException, Query, status
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from sqlalchemy import or_, func, delete, insert, update, select, text
from sqlalchemy.orm import Session, joinedload
from fastapi.security import OAuth2PasswordRequestForm
from .database import models, connection, crud, dtos
import json
from .auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    require_admin,
    get_password_hash,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    get_current_user_optional,
)
from sqlalchemy.exc import IntegrityError
from datetime import timedelta, datetime
import random
import string
from .scrapers.base import BaseScraper
from .scrapers.furb import FurbScraper
from .scrapers.unisc import UniscScraper
from .scrapers.utfpr import UtfprScraper
from .scrapers.uft import UftScraper
from .scrapers.unifacs import UnifacsScraper
from .scrapers.unioeste import UnioesteScraper
from .scrapers.ufnt import UfntScraper
from .scrapers.cefet import CefetScraper
from .scrapers.ufrj import UFRJScraper
from .scrapers.ufrj_pantheon import UFRJPantheonScraper
from .scrapers.uema import UemaScraper
from .scrapers.uems import UemsScraper
from .scrapers.faccat import FaccatScraper
from .scrapers.uff import UffScraper
from .scrapers.ufrgs import UfrgsScraper
from .scrapers.ucam import UcamScraper
from .scrapers.unijui import UnijuiScraper
from .scrapers.unialfa import UnialfaScraper
from .scrapers.univap import UnivapScraper
from .scrapers.pucgoias import PucGoiasScraper
from .scrapers.ufrn import UfrnScraper
from .scrapers.uepb import UepbScraper
from .scrapers.unc import UncScraper
from .scrapers.unifesspa import UnifesspaScraper
from .scrapers.uemg import UemgScraper
from .scrapers.unitau import UnitauScraper
import pandas as pd
from fastapi.responses import FileResponse, RedirectResponse, Response
import os
from datetime import datetime
from dotenv import load_dotenv
from .utils import admin_tasks
from .utils import citation_parser
from .utils import citation_network_service
from .topology import service as topology_service
from .topology import cache_lookup
from .utils.cache import (
    ENABLE_CACHE,
    topology_cache,
    topology_cached,
    analytics_cached,
    invalidate_topology,
    invalidate_analytics,
    invalidate_all,
    invalidate_stats,
    cache_stats as get_cache_stats,
)

load_dotenv()

import re


def sanitize_for_excel(text):
    if not isinstance(text, str):
        return text
    # Remove characters that are not allowed in XML 1.0 (Excel format)
    # This includes control characters that often appear in PDFs or botched scrapes
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x84\x86-\x9f]", "", text)


# Combinação padrão que a tela de Topologia abre (Analises.jsx: engine=ai, dataset=completo;
# Topologia.jsx: k=10, threshold=mean). Aquecer evita que o 1º usuário pague ~6-9 s.
TOPOLOGY_WARM_DEFAULTS = {"engine": "ai", "dataset": "completo", "k": 10, "threshold_method": "mean"}
_topology_warm_lock = threading.Lock()


def _topology_prewarm_enabled() -> bool:
    if not ENABLE_CACHE or os.getenv("PYTEST_CURRENT_TEST"):
        return False
    return os.getenv("TOPOLOGY_PREWARM", "true").strip().lower() not in ("false", "0", "no", "off")


def _run_topology_warm():
    # Uma thread de aquecimento por vez; chamadas concorrentes ficam em espera e
    # encontram o cache já preenchido (TTLCache) — não recomputam.
    with _topology_warm_lock:
        db = connection.SessionLocal()
        try:
            for label, warm in (
                ("topology", lambda: topology_service.get_topology_data(db, **TOPOLOGY_WARM_DEFAULTS)),
                ("tematica", lambda: _warm_tematica_defaults(db)),
            ):
                t0 = time.monotonic()
                try:
                    warm()
                    print(f"[{label}] cache aquecido em {time.monotonic() - t0:.1f}s")
                except Exception as e:
                    db.rollback()  # sessão utilizável para o próximo aquecimento
                    print(f"[{label}] pré-aquecimento falhou: {e}")
        finally:
            db.close()


def _warm_tematica_defaults(db):
    # O que a aba Temática pede ao abrir/trocar motor (Tematica.jsx + MetricasLSA.jsx: dataset=completo,
    # thematic-data sem engine, métricas group_by=ppg). Mesmos args da request → mesma chave de cache.
    _thematic_data_json(
        dataset="completo", engine="ai", university=None, ppg=None,
        fields=None, skip=0, limit=10000, db=db,
    )
    for engine in ("ai", "tfidf"):
        get_intra_cluster_metrics(engine=engine, dataset="completo", group_by="ppg", db=db)
        get_inter_cluster_metrics(engine=engine, dataset="completo", group_by="ppg", db=db)


def _topology_rewarm_loop():
    # Reaquece Topologia + Temática logo após o TTL (4 h) expirar, para os defaults não ficarem frios.
    # shortcut: após warm disparado pelo admin o ciclo dessincroniza (warm vira HIT e os defaults podem ficar
    # frios até o ciclo seguinte); alinhar ao último warm se isso incomodar.
    while True:
        time.sleep(topology_cache.ttl + 5)
        _run_topology_warm()


def warm_topology_cache_async():
    """Dispara o aquecimento do cache de topologia em thread daemon (não bloqueia request/startup)."""
    if not _topology_prewarm_enabled():
        return
    threading.Thread(target=_run_topology_warm, name="topology-warm", daemon=True).start()


@asynccontextmanager
async def lifespan(_app):
    warm_topology_cache_async()
    if _topology_prewarm_enabled():
        threading.Thread(target=_topology_rewarm_loop, name="topology-rewarm", daemon=True).start()
    yield


app = FastAPI(title="Academic Scraper API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)
# GZip externo ao CORS: em Starlette, o último add_middleware é o mais externo
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Busca semântica: corte de relevância e teto de resultados.
# Ordenação por similaridade desc já é garantida nos dois caminhos (Chroma/legado).
SEMANTIC_MIN_SIMILARITY = 0.5
SEMANTIC_MAX_RESULTS = 15

# Scraper registry: maps university key to its scraper class
SCRAPERS: dict[str, type[BaseScraper]] = {
    # "furb": FurbScraper,
    # "unisc": UniscScraper,
    # "utfpr": UtfprScraper,
    # "uft": UftScraper,
    # "unifacs": UnifacsScraper,
    # "unioeste": UnioesteScraper,
    # "ufnt": UfntScraper,
    # "cefet": CefetScraper,
    # "ufrj_pre": UFRJScraper,
    # "uema": UemaScraper,
    # "uems": UemsScraper,
    # "faccat": FaccatScraper,
    # "uff": UffScraper,
    # "ufrgs": UfrgsScraper,
    # "unijui": UnijuiScraper,
    # "unialfa": UnialfaScraper,
    # "univap": UnivapScraper,
    # "pucgoias": PucGoiasScraper,
    # "ufrn": UfrnScraper,
    # "uepb": UepbScraper,
    # "unc": UncScraper,
    # "ucam": UcamScraper,
    # "unifesspa": UnifesspaScraper,
    # "uemg": UemgScraper,
    # "unitau": UnitauScraper,
    # "ufrj_pos": UFRJPantheonScraper,
}

# Initialize DB (inclui cache OpenAlex e openalex_author_id)
models.Base.metadata.create_all(bind=connection.engine)

# Migração in-place para bancos já existentes (SQLite não adiciona coluna via create_all)
# FROZEN — não estender. Novo schema só via Alembic (backend/alembic, fluxo de DEV).
# Mantida por compatibilidade com bancos criados antes da baseline do Alembic.
def _ensure_openalex_schema():
    try:
        with connection.engine.connect() as conn:
            cols = [row[1] for row in conn.execute(text("PRAGMA table_info(canonical_authors)")).fetchall()]
            if "openalex_author_id" not in cols:
                conn.execute(text("ALTER TABLE canonical_authors ADD COLUMN openalex_author_id TEXT"))
                conn.commit()
            # índice único (NULLs múltiplos permitidos em SQLite)
            try:
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_canonical_authors_openalex_author_id ON canonical_authors (openalex_author_id)"))
                conn.commit()
            except Exception:
                pass
    except Exception as e:
        print(f"[openalex] migração in-place ignorada: {e}")

_ensure_openalex_schema()

# OPENALEX_API_KEY obrigatório — https://help.openalex.org/api/authentication/
import os as _os
if not _os.getenv("OPENALEX_API_KEY"):
    print("[openalex] AVISO: OPENALEX_API_KEY não configurado — chamadas OpenAlex retornarão 500. Gere em https://openalex.org/settings/api e configure no .env")

db_init = connection.SessionLocal()
try:
    admin = db_init.query(models.User).filter(models.User.username == "admin").first()
    if not admin:
        new_admin = models.User(
            username="admin",
            hashed_password=get_password_hash("admin123"),
            role="admin",
            ocupacao="Administrador",
            nivel_escolaridade="Pós-Doutorado",
        )
        db_init.add(new_admin)
        db_init.commit()
finally:
    db_init.close()


def get_db():
    db = connection.SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def read_root():
    return {"message": "Academic Scraper API is running"}


@app.post("/token")
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
):
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user.last_login = datetime.utcnow()
    db.commit()

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role},
        expires_delta=access_token_expires,
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
        },
    }


class UserCreate(BaseModel):
    username: str
    email: str
    password: str
    password_confirm: Optional[str] = None
    faixa_etaria: Optional[str] = None
    ocupacao: str
    nivel_escolaridade: str
    universidade: Optional[str] = None
    programa_pos_graduacao: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    email: str
    code: str
    new_password: str


class UserUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    faixa_etaria: Optional[str] = None
    ocupacao: Optional[str] = None
    nivel_escolaridade: Optional[str] = None
    universidade: Optional[str] = None
    programa_pos_graduacao: Optional[str] = None


class SavedPublicationCreate(BaseModel):
    publication_id: int


class SavedAnalysisCreate(BaseModel):
    title: str
    basket_ids: List[int]


@app.post("/register")
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    # 1. Email validation
    if "@" not in user.email or "." not in user.email:
        raise HTTPException(status_code=400, detail="O e-mail fornecido é inválido.")

    # 2. Password confirmation check
    if user.password_confirm and user.password != user.password_confirm:
        raise HTTPException(status_code=400, detail="As senhas não coincidem.")

    # 3. Check if username or email already exists
    db_user = models.User(
        username=user.username,
        email=user.email,
        hashed_password=get_password_hash(user.password),
        role="leitor",
        faixa_etaria=user.faixa_etaria,
        ocupacao=user.ocupacao,
        nivel_escolaridade=user.nivel_escolaridade,
        universidade=user.universidade,
        programa_pos_graduacao=user.programa_pos_graduacao,
    )
    try:
        db.add(db_user)
        db.commit()
        db.refresh(db_user)

        # Logar automaticamente
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": db_user.username}, expires_delta=access_token_expires
        )

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": {
                "id": db_user.id,
                "username": db_user.username,
                "email": db_user.email,
                "role": db_user.role,
            },
        }
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already exists",
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@app.post("/auth/forgot-password")
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    # Busca especificamente pelo campo de e-mail agora
    user = db.query(models.User).filter(models.User.email == req.email).first()
    if not user:
        return {"message": "Se o e-mail existir, um código de recuperação foi enviado."}

    # Generate 6-digit code
    code = "".join(random.choices(string.digits, k=6))
    user.reset_code = code
    user.reset_code_expires = datetime.utcnow() + timedelta(minutes=15)
    db.commit()

    # Simulate email sending
    print("\n" + "=" * 50)
    print(f"EMAIL DE RECUPERAÇÃO PARA: {req.email}")
    print(f"CÓDIGO: {code}")
    print("=" * 50 + "\n")

    return {"message": "Código de recuperação enviado para o seu e-mail."}


@app.post("/auth/reset-password")
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = (
        db.query(models.User)
        .filter(models.User.email == req.email, models.User.reset_code == req.code)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=400,
            detail="Código de recuperação inválido ou e-mail incorreto.",
        )

    if datetime.utcnow() > user.reset_code_expires:
        raise HTTPException(
            status_code=400, detail="Este código expirou. Solicite um novo."
        )

    # Reset password
    user.hashed_password = get_password_hash(req.new_password)
    user.reset_code = None
    user.reset_code_expires = None
    db.commit()

    return {"message": "Senha alterada com sucesso!"}


@app.get("/users")
def get_users(
    db: Session = Depends(get_db), current_user: models.User = Depends(require_admin)
):
    users = db.query(models.User).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "role": u.role,
            "ocupacao": u.ocupacao,
            "nivel_escolaridade": u.nivel_escolaridade,
            "universidade": u.universidade,
            "faixa_etaria": u.faixa_etaria,
            "programa_pos_graduacao": u.programa_pos_graduacao,
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "last_login": u.last_login.isoformat() if u.last_login else None,
        }
        for u in users
    ]


@app.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == "admin":
        raise HTTPException(status_code=400, detail="Cannot delete admin user")

    # Manually handle cascade deletion since sqlite/sqlalchemy might not have it configured
    try:
        db.query(models.SavedPublication).filter(
            models.SavedPublication.user_id == user_id
        ).delete()
        db.query(models.SavedAnalysis).filter(
            models.SavedAnalysis.user_id == user_id
        ).delete()
        db.query(models.SearchLog).filter(models.SearchLog.user_id == user_id).delete()
        db.query(models.AccessLog).filter(models.AccessLog.user_id == user_id).delete()
        db.query(models.AnalysisLog).filter(
            models.AnalysisLog.user_id == user_id
        ).delete()

        db.delete(user)
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error deleting user: {str(e)}")

    return {"message": "User deleted successfully"}


@app.put("/users/{user_id}")
def update_user(
    user_id: int,
    user_update: UserUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user_update.username is not None:
        user.username = user_update.username
    if user_update.email is not None:
        user.email = user_update.email
    if user_update.role is not None:
        user.role = user_update.role
    if user_update.faixa_etaria is not None:
        user.faixa_etaria = user_update.faixa_etaria
    if user_update.ocupacao is not None:
        user.ocupacao = user_update.ocupacao
    if user_update.nivel_escolaridade is not None:
        user.nivel_escolaridade = user_update.nivel_escolaridade
    if user_update.universidade is not None:
        user.universidade = user_update.universidade
    if user_update.programa_pos_graduacao is not None:
        user.programa_pos_graduacao = user_update.programa_pos_graduacao

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Username or email already taken")

    return {"message": "User updated successfully"}


@app.get("/users/me/saved-publications")
def get_saved_publications(
    db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)
):
    saved = (
        db.query(models.SavedPublication)
        .options(
            joinedload(models.SavedPublication.publication)
            .joinedload(models.Publication.ppg)
            .joinedload(models.PPG.university)
        )
        .filter(models.SavedPublication.user_id == current_user.id)
        .order_by(models.SavedPublication.saved_at.desc())
        .all()
    )

    result = []
    for s in saved:
        pub = s.publication
        if not pub:
            continue
        result.append(
            {
                "saved_id": s.id,
                "saved_at": s.saved_at.isoformat(),
                "publication_id": pub.id,
                "id": pub.id,
                "tipo_documento": pub.tipo_documento,
                "autor": pub.autor,
                "titulo": pub.titulo,
                "orientador": pub.orientador,
                "coorientador": pub.coorientador,
                "referencia": pub.referencia,
                "assuntos": pub.assuntos,
                "autores_secundarios": pub.autores_secundarios,
                "link_pdf": pub.link_pdf,
                "palavras_chave": pub.palavras_chave,
                "fonte_url": pub.fonte_url,
                "ano": pub.ano,
                "caminho_local": pub.caminho_local,
                "resumo": pub.resumo,
                "ppg": pub.ppg.nome_programa if pub.ppg else "N/A",
                "sigla": pub.ppg.sigla if pub.ppg else "N/A",
                "universidade": pub.ppg.university.name
                if pub.ppg and pub.ppg.university
                else "N/A",
                "status": pub.status,
            }
        )
    return result


@app.post("/users/me/saved-publications")
def save_publication(
    req: SavedPublicationCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    existing = (
        db.query(models.SavedPublication)
        .filter(
            models.SavedPublication.user_id == current_user.id,
            models.SavedPublication.publication_id == req.publication_id,
        )
        .first()
    )
    if existing:
        return {"message": "Already saved", "id": existing.id}

    new_saved = models.SavedPublication(
        user_id=current_user.id, publication_id=req.publication_id
    )
    db.add(new_saved)
    db.commit()
    db.refresh(new_saved)
    return {"message": "Publication saved successfully", "id": new_saved.id}


@app.delete("/users/me/saved-publications/{pub_id}")
def delete_saved_publication(
    pub_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    saved = (
        db.query(models.SavedPublication)
        .filter(
            models.SavedPublication.user_id == current_user.id,
            models.SavedPublication.publication_id == pub_id,
        )
        .first()
    )
    if not saved:
        raise HTTPException(status_code=404, detail="Saved publication not found")

    db.delete(saved)
    db.commit()
    return {"message": "Saved publication removed"}


@app.get("/users/me/saved-analyses")
def get_saved_analyses(
    db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)
):
    analyses = (
        db.query(models.SavedAnalysis)
        .filter(models.SavedAnalysis.user_id == current_user.id)
        .order_by(models.SavedAnalysis.saved_at.desc())
        .all()
    )
    result = []
    for a in analyses:
        basket = []
        try:
            basket = json.loads(a.basket_ids)
        except:
            pass
        result.append(
            {
                "id": a.id,
                "title": a.title,
                "basket_ids": basket,
                "saved_at": a.saved_at.isoformat(),
            }
        )
    return result


@app.post("/users/me/saved-analyses")
def save_analysis(
    req: SavedAnalysisCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    new_analysis = models.SavedAnalysis(
        user_id=current_user.id, title=req.title, basket_ids=json.dumps(req.basket_ids)
    )
    db.add(new_analysis)
    db.commit()
    db.refresh(new_analysis)
    return {"message": "Analysis saved successfully", "id": new_analysis.id}


@app.delete("/users/me/saved-analyses/{analysis_id}")
def delete_saved_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    analysis = (
        db.query(models.SavedAnalysis)
        .filter(
            models.SavedAnalysis.id == analysis_id,
            models.SavedAnalysis.user_id == current_user.id,
        )
        .first()
    )
    if not analysis:
        raise HTTPException(status_code=404, detail="Saved analysis not found")

    db.delete(analysis)
    db.commit()
    return {"message": "Saved analysis removed"}


def run_scraper_task(scraper: BaseScraper):
    university_name = scraper.university_name
    print(f"Starting {university_name} scraping task...")
    db = connection.SessionLocal()
    try:
        # Global title-based de-duplication
        existing_data = set(crud.get_all_publication_titles(db))
        print(
            f"Loaded {len(existing_data)} titles for de-duplication. New titles will be processed."
        )

        data = scraper.run(existing_urls=existing_data)
        print(f"DEBUG: Scraper returned {len(data)} items")

        # 1. Get/Create University
        uni = crud.get_or_create_university(
            db, name=university_name.upper(), region=scraper.region or "Sul"
        )

        # 2. Get/Create PPG (Associated with this specific University). Can be overridden per-item.
        default_ppg = None
        if scraper.ppg_name and scraper.ppg_name.lower() != "unknown":
            default_ppg = crud.get_or_create_ppg(
                db, name=scraper.ppg_name, university_id=uni.id
            )
        count = 0
        for item in data:
            print(
                f"DEBUG: Saving record {count + 1}/{len(data)}: {item.get('titulo', 'No Title')}"
            )
            # Get the ppg_name from item if it exists and remove it so it doesn't crash SQLAlchemy
            item_ppg_name = item.pop("ppg_name", scraper.ppg_name)
            current_ppg = crud.get_or_create_ppg(
                db, name=item_ppg_name, university_id=uni.id
            )

            # Defensive check: Filter out any keys that are not in the Publication model
            valid_columns = [c.name for c in models.Publication.__table__.columns]
            filtered_item = {k: v for k, v in item.items() if k in valid_columns}

            # 4. Create Publication associated with PPG
            crud.create_publication(db, filtered_item, current_ppg.id)
            count += 1

        print(f"Finished {university_name} scraping. Saved {count} records.")
        if count:
            # Totais mudaram — invalida /stats (demais escritas vêm de scripts,
            # cobertas pelo TTL 5 min do stats_cache)
            try:
                invalidate_stats()
            except Exception:
                pass
    except Exception as e:
        print(f"Error during scraping: {e}")
    finally:
        db.close()


class ScrapeRequest(BaseModel):
    universities: Optional[List[str]] = None


@app.get("/scrapers")
def get_scrapers():
    # Retorna a lista de scrapers disponíveis (chaves do dicionário)
    result = []
    for key in SCRAPERS.keys():
        if key == "ufrj_pre":
            name = "UFRJ (Pré-2018)"
        elif key == "ufrj_pos":
            name = "UFRJ (Pós-2018)"
        elif key == "pucgoias":
            name = "PUC GOIÁS"
        else:
            name = key.upper()
        result.append({"id": key, "name": name})
    return result


@app.post("/scrape")
def trigger_scrape_multiple(
    request: ScrapeRequest = None, current_user: models.User = Depends(require_admin)
):
    results = {}

    # Se a lista de universidades for fornecida e não for vazia, usamos ela. Caso contrário, usamos todas.
    target_scrapers = {}
    if request and request.universities:
        for u in request.universities:
            if u.lower() in SCRAPERS:
                target_scrapers[u.lower()] = SCRAPERS[u.lower()]
    else:
        target_scrapers = SCRAPERS

    for key, scraper_class in target_scrapers.items():
        try:
            scraper = scraper_class()
            run_scraper_task(scraper)
            results[key] = "success"
        except Exception as e:
            results[key] = f"failed: {str(e)}"
    return {"message": "Scraping finished", "results": results}


@app.post("/scrape/{university}")
def trigger_scrape(university: str, current_user: models.User = Depends(require_admin)):
    scraper_class = SCRAPERS.get(university.lower())
    if not scraper_class:
        raise HTTPException(
            status_code=404,
            detail=f"Scraper '{university}' not found. Available: {list(SCRAPERS.keys())}",
        )
    try:
        scraper = scraper_class()
        run_scraper_task(scraper)
        return {"message": f"{university.upper()} scraping finished successfully"}
    except Exception as e:
        return {"message": f"Scraping failed: {str(e)}"}


def get_ipg_map(
    db: Session,
    publication_ids: list[int] | None = None,
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    threshold_method: str = "mean",
    balance_by: str | None = None,
) -> Dict[int, float]:
    """
    Retorna dict {publication_id: ipg} via lookup no cache topológico persistido
    (ms por página). Sem run para a tupla (engine, dataset, k, método, balance),
    cai no pipeline full-dataset legado.
    """
    try:
        ids = list(publication_ids) if publication_ids is not None else None
        return cache_lookup.get_cached_ipg_map(
            db,
            ids,
            engine=engine,
            dataset=dataset,
            k=k,
            threshold_method=threshold_method,
            balance_by=balance_by,
        )
    except Exception as e:
        print(f"Erro ao gerar IPG map: {e}")
        return {}


@app.get("/publications/")
def read_publications(
    skip: int = 0,
    limit: int = 100,
    type: str = None,
    sort_by: str = "id",
    order: str = "asc",
    filters: str = None,
    search: str = None,
    ids: Optional[str] = None,
    include_ipg: bool = Query(False, description="inclui IPG topológico (custo extra; default false para evitar pagar topologia na Biblioteca)"),
    db: Session = Depends(get_db),
    current_user: Optional[models.User] = Depends(get_current_user_optional),
):
    filters_dict = {}
    if filters:
        try:
            filters_dict = json.loads(filters)
        except json.JSONDecodeError:
            pass

    if ids:
        try:
            ids_list = json.loads(ids)
            if isinstance(ids_list, list):
                filters_dict["ids"] = ids_list
        except json.JSONDecodeError:
            pass

    result = crud.get_publications(
        db,
        skip=skip,
        limit=limit,
        type_filter=type,
        sort_by=sort_by,
        order=order,
        filters=filters_dict,
        search=search,
    )

    # IPG topológico persistido (lookup por PK, ms) — opt-in (QW4)
    ipg_map = get_ipg_map(db, [pub.id for pub in result["data"]]) if include_ipg else {}

    # Map to DTO
    publications_dto = []
    for pub in result["data"]:
        pub_data = {
            "id": pub.id,
            "tipo_documento": pub.tipo_documento,
            "autor": pub.autor,
            "titulo": pub.titulo,
            "orientador": pub.orientador,
            "coorientador": pub.coorientador,
            "referencia": pub.referencia,
            "assuntos": pub.assuntos,
            "autores_secundarios": pub.autores_secundarios,
            "link_pdf": pub.link_pdf,
            "palavras_chave": pub.palavras_chave,
            "fonte_url": pub.fonte_url,
            "ano": pub.ano,
            "caminho_local": pub.caminho_local,
            "resumo": pub.resumo,
            "scraped_at": pub.scraped_at,
            "ppg": pub.ppg.nome_programa if pub.ppg else "N/A",
            "sigla": pub.ppg.sigla if pub.ppg else "N/A",
            "universidade": pub.ppg.university.name
            if pub.ppg and pub.ppg.university
            else "N/A",
            "ipg": ipg_map.get(pub.id) if include_ipg else None,
            "status": pub.status,
        }
        publications_dto.append(dtos.PublicationDTO(**pub_data))

    return {"data": publications_dto, "total": result["total"]}


def _chroma_semantic_hits(query_vector, university=None, ppg=None, doc_type="all"):
    """Busca no Chroma (ai/completo). Retorna None se indisponível/vazio (caller usa legado)."""
    from .vectorstore import store as _vs
    from .vectorstore.client import count as _chroma_count

    if not _vs.is_available():
        return None
    try:
        if _chroma_count("ai", "completo") == 0:
            return None
    except Exception:
        return None
    where = {}
    if university:
        where["universidade"] = university
    if ppg:
        where["ppg"] = ppg
    if doc_type and doc_type != "all":
        where["tipo_documento"] = doc_type
    try:
        hits = _vs.query_similar(
            "ai", "completo", query_vector,
            n_results=SEMANTIC_MAX_RESULTS, where=where or None,
            min_similarity=SEMANTIC_MIN_SIMILARITY,
        )
    except Exception as e:
        print(f"[chroma] query falhou, usando legado: {e}")
        return None
    return [(h["publication_id"], h["similarity"]) for h in hits]


def _semantic_response_from_ranking(db, ranked, skip, limit, include_ipg):
    """Monta o payload de /search/semantic a partir de [(pub_id, similaridade)]."""
    # Teto global: nunca retorna mais que SEMANTIC_MAX_RESULTS, já ordenados por relevância.
    ranked = list(ranked)[:SEMANTIC_MAX_RESULTS]
    total_relevant = len(ranked)
    limit = min(int(limit), SEMANTIC_MAX_RESULTS)
    page = ranked[skip : skip + limit]
    if not page:
        return {"data": [], "total": total_relevant}
    page_ids = [pid for pid, _ in page]
    ipg_map = get_ipg_map(db, page_ids) if include_ipg else {}
    pubs = (
        db.query(models.Publication)
        .options(
            joinedload(models.Publication.ppg).joinedload(models.PPG.university)
        )
        .filter(models.Publication.id.in_(page_ids))
        .all()
    )
    by_id = {p.id: p for p in pubs}
    sim_by_id = dict(page)
    final_pubs = []
    for pid in page_ids:
        pub = by_id.get(pid)
        if pub is None:
            continue
        sim = float(sim_by_id[pid])
        final_pubs.append(
            {
                "id": pub.id,
                "titulo": pub.titulo,
                "autor": pub.autor,
                "orientador": pub.orientador,
                "coorientador": pub.coorientador,
                "ano": pub.ano,
                "tipo_documento": pub.tipo_documento,
                "resumo": pub.resumo,
                "palavras_chave": pub.palavras_chave,
                "ppg": pub.ppg.nome_programa if pub.ppg else "N/A",
                "sigla": pub.ppg.sigla if pub.ppg else "N/A",
                "universidade": pub.ppg.university.name
                if pub.ppg and pub.ppg.university
                else "N/A",
                "link_pdf": pub.link_pdf,
                "caminho_local": pub.caminho_local,
                "fonte_url": pub.fonte_url,
                "ipg": ipg_map.get(pub.id) if include_ipg else None,
                "status": pub.status,
                "similarity": sim,
            }
        )
    return {"data": final_pubs, "total": total_relevant}


def _resolve_result_vectors(db, results, engine, dataset):
    """Vetores p/ linhas de embedding já carregadas: 1 fetch Chroma + fallback SQLite."""
    from .vectorstore import store as _vs

    ids = [
        r.publication_id for r in results
        if getattr(r, "publication_id", None) is not None
    ]
    if not ids:
        return {}
    try:
        return _vs.resolve_vectors(db, dataset=dataset, engine=engine, publication_ids=ids)
    except Exception as e:
        print(f"[chroma] resolve falhou, usando legado: {e}")
        import json as _json

        out = {}
        for r in results:
            if engine == "tfidf":
                raw = (
                    getattr(r, "vetorizacao_tf_idf_2gram", None)
                    if dataset == "pares"
                    else getattr(r, "vetorizacao_tf_idf", None)
                )
            else:
                raw = getattr(r, "embeddings_ia", None)
            if raw:
                try:
                    out[r.publication_id] = _json.loads(raw)
                except Exception:
                    continue
        return out


@app.get("/search/semantic")
def semantic_search(
    query: str,
    skip: int = 0,
    limit: int = 15,
    type: str = "all",
    university: str = None,
    ppg: str = None,
    include_ipg: bool = Query(False, description="inclui IPG topológico (custo extra)"),
    db: Session = Depends(get_db),
):
    """
    Realiza busca vetorial (semântica) usando embeddings da OpenAI com paginação e threshold de relevância.
    Retorna no máximo SEMANTIC_MAX_RESULTS itens com similaridade >= SEMANTIC_MIN_SIMILARITY,
    ordenados por relevância desc.
    """
    if not query:
        return {"data": [], "total": 0}
    limit = min(int(limit), SEMANTIC_MAX_RESULTS)

    from .utils.ai_handler import AIHandler
    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np
    import json

    try:
        ai = AIHandler()
        print(f"[semantic_search] Gerando embedding OpenAI para busca: query='{query}'")
        query_vector = ai.get_embedding(query)
        print(f"[semantic_search] Embedding gerado com sucesso (dim={len(query_vector)}) para query='{query}'")

        # Caminho ChromaDB (ai/completo) — dispensa carregar 5k vetores do SQLite.
        chroma_hits = _chroma_semantic_hits(query_vector, university, ppg, type)
        if chroma_hits is not None:
            return _semantic_response_from_ranking(
                db, chroma_hits, skip, limit, include_ipg
            )

        # Legado: SQLite/Chroma via dual-read (usado quando o Chroma está
        # desligado ou ainda vazio). As colunas densas foram removidas do
        # SQLite (migração p/ ChromaDB) — ler via store.resolve_vectors().
        from .vectorstore import store as _vs_legacy

        pub_stmt = db.query(models.Publication.id).join(models.PPG)
        if university:
            pub_stmt = pub_stmt.join(
                models.University, models.PPG.university_id == models.University.id
            ).filter(models.University.name == university)
        if ppg:
            pub_stmt = pub_stmt.filter(models.PPG.nome_programa == ppg)
        if type and type != "all":
            pub_stmt = pub_stmt.filter(models.Publication.tipo_documento == type)

        candidate_ids = [r[0] for r in pub_stmt.all()]
        if not candidate_ids:
            return {"data": [], "total": 0}

        vec_map = _vs_legacy.resolve_vectors(
            db, dataset="completo", engine="ai", publication_ids=candidate_ids
        )
        # Ignora vetores com dimensão divergente da query
        qdim = len(query_vector)
        pub_ids, vectors = [], []
        for pid in candidate_ids:
            vec = vec_map.get(int(pid))
            if vec is not None and len(vec) == qdim:
                pub_ids.append(int(pid))
                vectors.append(vec)

        if not vectors:
            return {"data": [], "total": 0}

        vectors = np.array(vectors)
        query_vec = np.array(query_vector).reshape(1, -1)

        similarities = cosine_similarity(query_vec, vectors)[0]

        # Filtrar por threshold de relevância (>= SEMANTIC_MIN_SIMILARITY)
        relevant_indices = np.where(similarities >= SEMANTIC_MIN_SIMILARITY)[0]

        if len(relevant_indices) == 0:
            return {"data": [], "total": 0}

        # Ordenar por similaridade desc (apenas os relevantes) + teto global
        relevant_similarities = similarities[relevant_indices]
        sorted_rel_indices = relevant_indices[np.argsort(relevant_similarities)[::-1]]
        sorted_rel_indices = sorted_rel_indices[:SEMANTIC_MAX_RESULTS]

        total_relevant = len(sorted_rel_indices)

        # Aplicar paginação (skip/limit)
        paginated_indices = sorted_rel_indices[skip : skip + limit]

        page_ids = [pub_ids[int(idx)] for idx in paginated_indices]
        sim_by_id = {pub_ids[int(idx)]: float(similarities[idx]) for idx in paginated_indices}
        pubs = (
            db.query(models.Publication)
            .options(
                joinedload(models.Publication.ppg).joinedload(models.PPG.university)
            )
            .filter(models.Publication.id.in_(page_ids))
            .all()
        )
        by_id = {p.id: p for p in pubs}
        ipg_map = get_ipg_map(db, page_ids) if include_ipg else {}

        final_pubs = []
        for pid in page_ids:
            pub = by_id.get(pid)
            if pub is None:
                continue
            sim = sim_by_id[pid]

            final_pubs.append(
                {
                    "id": pub.id,
                    "titulo": pub.titulo,
                    "autor": pub.autor,
                    "orientador": pub.orientador,
                    "coorientador": pub.coorientador,
                    "ano": pub.ano,
                    "tipo_documento": pub.tipo_documento,
                    "resumo": pub.resumo,
                    "palavras_chave": pub.palavras_chave,
                    "ppg": pub.ppg.nome_programa if pub.ppg else "N/A",
                    "sigla": pub.ppg.sigla if pub.ppg else "N/A",
                    "universidade": pub.ppg.university.name
                    if pub.ppg and pub.ppg.university
                    else "N/A",
                    "link_pdf": pub.link_pdf,
                    "caminho_local": pub.caminho_local,
                    "fonte_url": pub.fonte_url,
                    "ipg": ipg_map.get(pub.id) if include_ipg else None,
                    "status": pub.status,
                    "similarity": sim,
                }
            )

        return {"data": final_pubs, "total": total_relevant}

    except Exception as e:
        print(f"Erro na busca semântica: {e}")
        raise HTTPException(
            status_code=500, detail="Erro ao processar busca semântica."
        )


@app.get("/publications/{pub_id}/pdf")
def get_pdf(pub_id: int, part: int = 1, db: Session = Depends(get_db)):
    pub = crud.get_publication(db, pub_id)
    if not pub or not pub.caminho_local:
        raise HTTPException(status_code=404, detail="PDF não encontrado")

    paths = [p.strip() for p in pub.caminho_local.split("|")]
    if part < 1 or part > len(paths):
        raise HTTPException(status_code=404, detail=f"Parte {part} não encontrada")

    filepath = paths[part - 1]

    if filepath.startswith("http://") or filepath.startswith("https://"):
        return RedirectResponse(url=filepath, status_code=307)

    if not os.path.exists(filepath):
        # Tenta sanitizar o caminho se for Windows
        filepath = filepath.replace("\\", "/")
        if not os.path.exists(filepath):
            raise HTTPException(
                status_code=404, detail=f"Arquivo não encontrado: {filepath}"
            )

    return FileResponse(filepath, media_type="application/pdf")


@app.get("/stats")
def read_stats(db: Session = Depends(get_db)):
    return crud.get_publication_stats(db)


@app.get("/universities/")
def read_universities(db: Session = Depends(get_db)):
    universities = db.query(models.University).all()
    return [{"id": u.id, "name": u.name, "region": u.region} for u in universities]


@app.get("/export/csv")
def export_csv(
    type: str = None,
    sort_by: str = "id",
    order: str = "asc",
    filters: str = None,
    ids: str = None,
    search: str = None,
    db: Session = Depends(get_db),
):
    ids_list = None
    if ids:
        try:
            ids_list = json.loads(ids)
        except json.JSONDecodeError:
            pass

    if ids_list:
        # If specific IDs are selected, ignore other filters
        pubs = (
            db.query(models.Publication)
            .options(
                joinedload(models.Publication.ppg).joinedload(models.PPG.university)
            )
            .filter(models.Publication.id.in_(ids_list))
            .all()
        )
    else:
        filters_dict = None
        if filters:
            try:
                filters_dict = json.loads(filters)
            except json.JSONDecodeError:
                pass

        # Use crud.get_publications but without limit to get all filtered data
        result = crud.get_publications(
            db,
            limit=None,
            type_filter=type,
            sort_by=sort_by,
            order=order,
            filters=filters_dict,
            search=search,
        )
        pubs = result["data"]

    # Convert to list of dicts
    data = []
    for p in pubs:
        data.append(
            {
                "ID": p.id,
                "Universidade": p.ppg.university.name
                if p.ppg and p.ppg.university
                else "N/A",
                "PPG": p.ppg.nome_programa if p.ppg else "N/A",
                "Sigla": p.ppg.sigla if p.ppg else "N/A",
                "Tipo_documento": p.tipo_documento,
                "Autor": p.autor,
                "Título": p.titulo,
                "Orientador": p.orientador,
                "Coorientador": p.coorientador,
                "Referência": p.referencia,
                "Assuntos": p.assuntos,
                "Palavras_Chave": p.palavras_chave,
                "Link_PDF": p.link_pdf,
                "Fonte_URL": p.fonte_url,
                "Ano": p.ano,
                "Caminho_Local": p.caminho_local,
                "Resumo": p.resumo,
                "Status": p.status,
            }
        )

    df = pd.DataFrame(data)
    filename = f"export_academic_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    filepath = os.path.join(os.getcwd(), filename)
    df.to_csv(filepath, index=False, encoding="utf-8-sig")

    return FileResponse(filepath, media_type="text/csv", filename=filename)


@app.get("/export/excel")
def export_excel(
    type: str = None,
    sort_by: str = "id",
    order: str = "asc",
    filters: str = None,
    ids: str = None,
    search: str = None,
    db: Session = Depends(get_db),
):
    ids_list = None
    if ids:
        try:
            ids_list = json.loads(ids)
        except json.JSONDecodeError:
            pass

    if ids_list:
        pubs = (
            db.query(models.Publication)
            .options(
                joinedload(models.Publication.ppg).joinedload(models.PPG.university)
            )
            .filter(models.Publication.id.in_(ids_list))
            .all()
        )
    else:
        filters_dict = None
        if filters:
            try:
                filters_dict = json.loads(filters)
            except json.JSONDecodeError:
                pass

        # Use crud.get_publications but without limit to get all filtered data
        result = crud.get_publications(
            db,
            limit=None,
            type_filter=type,
            sort_by=sort_by,
            order=order,
            filters=filters_dict,
            search=search,
        )
        pubs = result["data"]

    data = []
    for p in pubs:
        data.append(
            {
                "ID": p.id,
                "Universidade": sanitize_for_excel(
                    p.ppg.university.name if p.ppg and p.ppg.university else "N/A"
                ),
                "PPG": sanitize_for_excel(p.ppg.nome_programa if p.ppg else "N/A"),
                "Sigla": sanitize_for_excel(p.ppg.sigla if p.ppg else "N/A"),
                "Tipo_documento": sanitize_for_excel(p.tipo_documento),
                "Autor": sanitize_for_excel(p.autor),
                "Título": sanitize_for_excel(p.titulo),
                "Orientador": sanitize_for_excel(p.orientador),
                "Coorientador": sanitize_for_excel(p.coorientador),
                "Referência": sanitize_for_excel(p.referencia),
                "Assuntos": sanitize_for_excel(p.assuntos),
                "Palavras_Chave": sanitize_for_excel(p.palavras_chave),
                "Link_PDF": p.link_pdf,
                "Fonte_URL": p.fonte_url,
                "Ano": p.ano,
                "Caminho_Local": p.caminho_local,
                "Resumo": sanitize_for_excel(p.resumo),
                "Status": sanitize_for_excel(p.status),
            }
        )

    try:
        df = pd.DataFrame(data)
        filename = (
            f"export_academic_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        )
        filepath = os.path.join(os.getcwd(), filename)
        df.to_excel(filepath, index=False, engine="openpyxl")
        return FileResponse(
            filepath,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=filename,
        )
    except Exception as e:
        log_path = r"c:\Users\vande\Documents\Mestrado Alana\Maiko-dissertação\Scraping Teses e Dissertações\backend\export_error.log"
        with open(log_path, "a") as f:
            f.write(f"{datetime.now()}: Error exporting to Excel: {str(e)}\n")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/analytics/ppg-types")
def analytics_ppg_types(db: Session = Depends(get_db)):
    return crud.get_analytics_ppg_types(db)


@app.get("/analytics/ppg-years")
def analytics_ppg_years(db: Session = Depends(get_db)):
    return crud.get_analytics_ppg_years(db)


@app.get("/analytics/ppg-missing")
def analytics_ppg_missing(db: Session = Depends(get_db)):
    return crud.get_analytics_ppg_missing(db)


@app.get("/analytics/keywords")
def analytics_keywords(limit: int = 50, db: Session = Depends(get_db)):
    return crud.get_analytics_keywords(db, limit)


@app.get("/analytics/keywords-by-ppg")
def analytics_keywords_by_ppg(db: Session = Depends(get_db)):
    return crud.get_analytics_keywords_by_ppg(db)


@app.get("/analytics/keywords-by-year")
def analytics_keywords_by_year(db: Session = Depends(get_db)):
    return crud.get_analytics_keywords_by_year(db)


@app.get("/analytics/keywords-by-grade")
def analytics_keywords_by_grade(
    year: Optional[int] = None, db: Session = Depends(get_db)
):
    return crud.get_analytics_keywords_by_grade(db, year)


@app.get("/analytics/keywords-by-region")
def analytics_keywords_by_region(
    year: Optional[int] = None, db: Session = Depends(get_db)
):
    return crud.get_analytics_keywords_by_region(db, year)


@app.get("/analytics/stats-by-grade")
def analytics_stats_by_grade(db: Session = Depends(get_db)):
    return crud.get_analytics_stats_by_grade(db)


@app.get("/analytics/stats-by-region")
def analytics_stats_by_region(db: Session = Depends(get_db)):
    return crud.get_analytics_stats_by_region(db)


@app.get("/analytics/keywords-evolution")
def analytics_keywords_evolution(
    keywords: List[str] = Query(default=[]), db: Session = Depends(get_db)
):
    return crud.get_analytics_keyword_evolution(db, keywords)


@app.get("/analytics/publications-by-year")
def analytics_publications_by_year(db: Session = Depends(get_db)):
    return crud.get_analytics_publications_by_year(db)


@app.get("/analytics/sample")
def analytics_sample(db: Session = Depends(get_db)):
    return crud.get_analytics_sample(db)


@app.get("/analytics/capes-pyramid")
def read_capes_pyramid(db: Session = Depends(get_db)):
    return crud.get_capes_stats(db)


@app.get("/analytics/programs-by-grade")
def read_programs_by_grade(grade: str, period: str, db: Session = Depends(get_db)):
    return crud.get_programs_by_grade(db, grade, period)


@app.get("/analytics/tracking")
def read_analysis_tracking(db: Session = Depends(get_db)):
    return crud.get_analysis_tracking_stats(db)


class CustomTopicRequest(BaseModel):
    publication_ids: List[int]


@app.post("/analytics/custom-topic")
def analytics_custom_topic(
    request: CustomTopicRequest,
    db: Session = Depends(get_db),
    current_user: Optional[models.User] = Depends(get_current_user_optional),
):
    try:
        # Log analysis for each publication
        for pub_id in request.publication_ids:
            new_log = models.AnalysisLog(
                publication_id=pub_id, user_id=current_user.id if current_user else None
            )
            db.add(new_log)
        db.commit()
        return crud.get_custom_topic_analytics(db, request.publication_ids)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analytics/log-search")
def log_search(
    query: str = Query(...),
    mode: Optional[str] = Query(None),
    result_count: Optional[int] = Query(None),
    filters: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[models.User] = Depends(get_current_user_optional),
):
    entry = crud.log_search(
        db,
        query,
        user_id=current_user.id if current_user else None,
        mode=mode,
        result_count=result_count,
        filters=filters,
    )
    if entry is None:
        return {"message": "Query too short"}
    return {"message": "Search logged"}


@app.get("/analytics/usage-timeseries")
def get_usage_timeseries(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    return crud.get_usage_timeseries(db, days)


@app.get("/analytics/zero-result-searches")
def get_zero_result_searches(
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    return crud.get_zero_result_searches(db, limit)


class UsageEventRequest(BaseModel):
    event: str
    session_id: Optional[str] = None
    props: Optional[Dict[str, Any]] = None


@app.post("/analytics/event")
def log_usage_event(
    payload: UsageEventRequest,
    db: Session = Depends(get_db),
    current_user: Optional[models.User] = Depends(get_current_user_optional),
):
    entry = crud.log_event(
        db,
        payload.event,
        session_id=payload.session_id,
        user_id=current_user.id if current_user else None,
        props=payload.props,
    )
    if entry is None:
        raise HTTPException(status_code=400, detail="Evento desconhecido")
    return {"message": "Event logged"}


@app.get("/analytics/engagement")
def get_engagement(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    return crud.get_engagement_summary(db, days)


@app.get("/analytics/search-insights")
def get_search_insights(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    return crud.get_search_insights(db, days)


@app.get("/analytics/collection-interest")
def get_collection_interest(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    return crud.get_collection_interest(db, days)


@app.post("/publications/{pub_id}/view")
def track_publication_view(
    pub_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[models.User] = Depends(get_current_user_optional),
):
    new_access = models.AccessLog(
        publication_id=pub_id, user_id=current_user.id if current_user else None
    )
    db.add(new_access)
    db.commit()
    return {"message": "Access tracked"}


@app.get("/analytics/popular-searches")
def get_popular_searches(
    db: Session = Depends(get_db), current_user: models.User = Depends(require_admin)
):
    results = (
        db.query(models.SearchLog.query, func.count(models.SearchLog.id).label("count"))
        .group_by(models.SearchLog.query)
        .order_by(func.count(models.SearchLog.id).desc())
        .limit(10)
        .all()
    )

    return [{"term": r[0], "count": r[1]} for r in results]


@app.get("/analytics/popular-publications")
def get_popular_publications(
    db: Session = Depends(get_db), current_user: models.User = Depends(require_admin)
):
    # Combine AccessLogs, SavedPublications and AnalysisLogs counts
    accesses = (
        db.query(
            models.AccessLog.publication_id,
            func.count(models.AccessLog.id).label("access_count"),
        )
        .group_by(models.AccessLog.publication_id)
        .subquery()
    )

    saves = (
        db.query(
            models.SavedPublication.publication_id,
            func.count(models.SavedPublication.id).label("save_count"),
        )
        .group_by(models.SavedPublication.publication_id)
        .subquery()
    )

    analyses = (
        db.query(
            models.AnalysisLog.publication_id,
            func.count(models.AnalysisLog.id).label("analysis_count"),
        )
        .group_by(models.AnalysisLog.publication_id)
        .subquery()
    )

    results = (
        db.query(
            models.Publication,
            func.coalesce(accesses.c.access_count, 0).label("access_count"),
            func.coalesce(saves.c.save_count, 0).label("save_count"),
            func.coalesce(analyses.c.analysis_count, 0).label("analysis_count"),
        )
        .outerjoin(accesses, models.Publication.id == accesses.c.publication_id)
        .outerjoin(saves, models.Publication.id == saves.c.publication_id)
        .outerjoin(analyses, models.Publication.id == analyses.c.publication_id)
        .order_by(
            (
                func.coalesce(accesses.c.access_count, 0)
                + func.coalesce(saves.c.save_count, 0)
                + func.coalesce(analyses.c.analysis_count, 0)
            ).desc()
        )
        .limit(10)
        .all()
    )

    return [
        {
            "id": r[0].id,
            "titulo": r[0].titulo,
            "access_count": r[1],
            "save_count": r[2],
            "analysis_count": r[3],
            "total_score": r[1] + r[2] + r[3],
        }
        for r in results
    ]


@app.get("/analytics/thematic-data")
def get_thematic_data(
    dataset: str = Query("completo", pattern="^(completo|reduzido|pares)$"),
    engine: str = Query("ai", pattern="^(ai|tfidf)$"),
    university: Optional[str] = Query(None),
    ppg: Optional[str] = Query(None),
    fields: Optional[str] = Query(None, description="csv de campos: id,titulo,universidade,programa,sigla,regiao,nota_capes,tipo,similaridade,similaridade_ia,x,y,z,x_ia,y_ia,z_ia"),
    skip: int = Query(0, ge=0),
    limit: int = Query(10000, ge=1, le=10000),
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Retorna dados de coordenadas para a visualização 3D temática.
    Filtros server-side (university/ppg) evitam transferir corpus inteiro quando a Temática filtra 1 PPG.
    Compat: sem filtros retorna corpus completo como antes.
    """
    body = _thematic_data_json(
        dataset=dataset, engine=engine, university=university, ppg=ppg,
        fields=fields, skip=skip, limit=limit, response=response, db=db,
    )
    headers = dict(response.headers) if response is not None else None
    return Response(content=body, media_type="application/json", headers=headers)


@topology_cached
def _thematic_data_json(dataset, engine, university, ppg, fields, skip, limit, response=None, db=None):
    """Corpo de thematic-data já serializado: o cache guarda bytes, e o HIT não repete
    jsonable_encoder + json.dumps de ~4.8k itens (~0,1-0,7 s por request)."""
    model_cls = (
        models.PublicationEmbeddingReduzido
        if dataset in ("reduzido", "pares")
        else models.PublicationEmbedding
    )
    # Query base com join para permitir WHERE por universidade/ppg
    query = db.query(model_cls).options(
        joinedload(model_cls.publication).joinedload(models.Publication.ppg).joinedload(models.PPG.university)
    ).join(models.Publication, model_cls.publication_id == models.Publication.id)

    _has_ppg_join = False
    if university is not None and university.strip() != "":
        uni_clean = university.strip()
        query = query.join(models.PPG, models.Publication.ppg_id == models.PPG.id).join(
            models.University, models.PPG.university_id == models.University.id
        )
        _has_ppg_join = True
        # case-insensitive para alinhar com cache canonicalize(lower)
        query = query.filter(func.lower(models.University.name) == uni_clean.lower())
    if ppg is not None and ppg.strip() != "":
        ppg_clean = ppg.strip()
        if not _has_ppg_join:
            query = query.join(models.PPG, models.Publication.ppg_id == models.PPG.id)
            _has_ppg_join = True
        query = query.filter(func.lower(models.PPG.nome_programa) == ppg_clean.lower())

    # Paginação server-side (para LOD futuro); mantém compat quando limit=10000
    if skip != 0 or limit != 10000:
        results = query.offset(skip).limit(limit).all()
    else:
        results = query.all()

    data = []
    for r in results:
        # Extrair coordenadas TF-IDF se existirem
        coords_tfidf = [0, 0, 0]
        coords_col = (
            r.coordenadas_tf_idf_2gram if dataset == "pares" else r.coordenadas_tf_idf
        )
        if coords_col:
            try:
                coords_tfidf = json.loads(coords_col)
            except:
                pass

        # Extrair coordenadas IA se existirem
        coords_ia = [0, 0, 0]
        if r.coordenadas_embeddings_ia:
            try:
                coords_ia = json.loads(r.coordenadas_embeddings_ia)
            except:
                pass

        data.append(
            {
                "id": r.publication_id,
                "titulo": r.publication.titulo if r.publication else "N/A",
                "universidade": r.publication.ppg.university.name
                if r.publication and r.publication.ppg and r.publication.ppg.university
                else "N/A",
                "programa": r.publication.ppg.nome_programa
                if r.publication and r.publication.ppg
                else "N/A",
                "sigla": r.publication.ppg.sigla
                if r.publication and r.publication.ppg
                else "N/A",
                "regiao": r.publication.ppg.university.region
                if r.publication and r.publication.ppg and r.publication.ppg.university
                else "N/A",
                "nota_capes": r.publication.ppg.nota_capes
                if r.publication and r.publication.ppg
                else "N/A",
                "tipo": r.publication.tipo_documento if r.publication else "N/A",
                "similaridade": r.similaridade_cos_tf_idf_2gram
                if dataset == "pares"
                else r.similaridade_cos_tf_idf,
                "similaridade_ia": r.similaridade_cos_embeddings_ia,
                "x": coords_tfidf[0],
                "y": coords_tfidf[1],
                "z": coords_tfidf[2],
                "x_ia": coords_ia[0],
                "y_ia": coords_ia[1],
                "z_ia": coords_ia[2],
            }
        )

    # Projeção server-side via ?fields= (reduz payload 2-5 MB → 200-600 KB)
    if fields is not None and fields.strip() != "":
        allowed = {"id","titulo","universidade","programa","sigla","regiao","nota_capes","tipo","similaridade","similaridade_ia","x","y","z","x_ia","y_ia","z_ia"}
        requested = [f.strip() for f in fields.split(",") if f.strip() in allowed]
        if requested:
            data = [{k: v for k, v in item.items() if k in requested} for item in data]

    # Headers informativos (não quebram compat; útil para debug/Datadog)
    if response is not None:
        try:
            response.headers["X-Total-Count"] = str(len(data))
            if university and university.strip():
                response.headers["X-Filter-University"] = university.strip()
            if ppg and ppg.strip():
                response.headers["X-Filter-PPG"] = ppg.strip()
        except Exception:
            pass

    # Mesmos parâmetros do JSONResponse do FastAPI (compacto, UTF-8, NaN vira erro)
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


@app.get("/analytics/clusters")
@topology_cached
def get_clusters(
    k: int = 5,
    university: str = None,
    ppg: str = None,
    engine: str = "tfidf",
    dataset: str = "completo",
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Realiza o agrupamento (clustering) das publicações usando K-Means.
    Permite filtrar por universidade ou programa para análise local.
    """
    if k < 2 or k > 7:
        raise HTTPException(
            status_code=400, detail="O número de clusters deve estar entre 2 e 7."
        )

    model_cls = (
        models.PublicationEmbeddingReduzido
        if dataset in ("reduzido", "pares")
        else models.PublicationEmbedding
    )
    query = db.query(model_cls).join(models.Publication)

    if university:
        query = (
            query.join(models.PPG)
            .join(models.University)
            .filter(models.University.name == university)
        )
    if ppg:
        # Se ppg for fornecido, garantir que estamos no join do PPG
        if not university:
            query = query.join(models.PPG)
        query = query.filter(models.PPG.nome_programa == ppg)

    results = query.all()

    # Extrair vetores (Engine-dependent) — Chroma primeiro, SQLite como fallback
    vec_map = _resolve_result_vectors(db, results, engine, dataset)
    vectors = []
    pub_ids = []
    for r in results:
        v = vec_map.get(r.publication_id)
        if v is not None:
            vectors.append(v)
            pub_ids.append(r.publication_id)

    if not vectors:
        return {}

    # Executar K-Means
    from sklearn.cluster import KMeans
    import numpy as np

    X = np.array(vectors)
    kmeans = KMeans(n_clusters=k, random_state=42, n_init="auto")
    labels = kmeans.fit_predict(X)

    # Mapear IDs para labels
    cluster_mapping = {int(pub_ids[i]): int(labels[i]) for i in range(len(pub_ids))}

    return cluster_mapping


@app.get("/analytics/metrics/intra-cluster")
@topology_cached
def get_intra_cluster_metrics(
    university: str = None,
    ppg: str = None,
    engine: str = "tfidf",
    dataset: str = "completo",
    group_by: str = "ppg",
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Calcula a Coesão Temática (Similaridade Intra-Cluster) para cada PPG, Região ou Nota CAPES.
    Média da distância de cosseno pairwise entre todos os vetores dentro do PPG/Região/Nota.
    """
    model_cls = (
        models.PublicationEmbeddingReduzido
        if dataset in ("reduzido", "pares")
        else models.PublicationEmbedding
    )
    query = (
        db.query(model_cls)
        .options(
            joinedload(model_cls.publication)
            .joinedload(models.Publication.ppg)
            .joinedload(models.PPG.university)
        )
        .join(models.Publication)
        .join(models.PPG)
    )

    if university:
        query = query.join(models.University).filter(
            models.University.name == university
        )
    if ppg:
        query = query.filter(models.PPG.nome_programa == ppg)

    results = query.all()

    group_vectors = {}
    group_info = {}
    vec_map = _resolve_result_vectors(db, results, engine, dataset)
    for r in results:
        v = vec_map.get(r.publication_id)

        if v is not None and r.publication and r.publication.ppg:
            try:
                uni_name = (
                    r.publication.ppg.university.acronym
                    if r.publication.ppg.university
                    and r.publication.ppg.university.acronym
                    else (
                        r.publication.ppg.university.name
                        if r.publication.ppg.university
                        else "N/A"
                    )
                )
                ppg_sigla = (
                    r.publication.ppg.sigla if r.publication.ppg.sigla else "N/A"
                )
                regiao = (
                    r.publication.ppg.university.region
                    if r.publication.ppg.university and r.publication.ppg.university.region
                    else "N/A"
                )
                nota = (
                    str(r.publication.ppg.nota_capes)
                    if r.publication.ppg.nota_capes
                    else "N/A"
                )

                if group_by == "regiao":
                    group_key = regiao
                elif group_by == "nota":
                    group_key = f"Nota {nota}" if nota != "N/A" else "Sem Nota"
                else:  # "ppg"
                    group_key = f"{ppg_sigla}/{uni_name}"

                if group_key not in group_vectors:
                    group_vectors[group_key] = []
                    group_info[group_key] = {
                        "regiao": regiao,
                        "nota": nota,
                        "ano_criacao": r.publication.ppg.ano_criacao
                        if r.publication.ppg.ano_criacao
                        else None,
                    }
                group_vectors[group_key].append(v)
            except:
                continue

    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np

    metrics = []
    for key, vectors in group_vectors.items():
        size = len(vectors)
        if size > 1:
            X = np.array(vectors)
            sim_matrix = cosine_similarity(X)
            sum_upper = np.triu(sim_matrix, 1).sum()
            num_pairs = size * (size - 1) / 2
            cohesion = float(sum_upper / num_pairs)
        elif size == 1:
            cohesion = 1.0  # Perfeita coesão para 1 doc
        else:
            continue

        metrics.append(
            {
                "ppg": key,
                "cohesion": cohesion,
                "size": size,
                "regiao": group_info[key]["regiao"],
                "nota": group_info[key]["nota"],
                "ano_criacao": group_info[key]["ano_criacao"],
            }
        )

    metrics.sort(key=lambda x: x["cohesion"], reverse=True)
    return metrics


@app.get("/analytics/metrics/inter-cluster")
@topology_cached
def get_inter_cluster_metrics(
    university: str = None,
    ppg: str = None,
    engine: str = "tfidf",
    dataset: str = "completo",
    group_by: str = "ppg",
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Calcula a Proximidade Semântica (Similaridade Inter-Cluster) entre PPGs, Regiões ou Notas CAPES.
    Calcula o centróide por grupo e a similaridade de cosseno cruzada entre eles.
    """
    model_cls = (
        models.PublicationEmbeddingReduzido
        if dataset in ("reduzido", "pares")
        else models.PublicationEmbedding
    )
    query = (
        db.query(model_cls)
        .options(
            joinedload(model_cls.publication)
            .joinedload(models.Publication.ppg)
            .joinedload(models.PPG.university)
        )
        .join(models.Publication)
        .join(models.PPG)
    )

    if university:
        query = query.join(
            models.University, models.PPG.university_id == models.University.id
        ).filter(models.University.name == university)
    if ppg:
        query = query.filter(models.PPG.nome_programa == ppg)

    results = query.all()

    group_vectors = {}
    group_info = {}
    vec_map = _resolve_result_vectors(db, results, engine, dataset)
    for r in results:
        v = vec_map.get(r.publication_id)

        if v is not None and r.publication and r.publication.ppg:
            try:
                uni_name = (
                    r.publication.ppg.university.acronym
                    if r.publication.ppg.university
                    and r.publication.ppg.university.acronym
                    else (
                        r.publication.ppg.university.name
                        if r.publication.ppg.university
                        else "N/A"
                    )
                )
                ppg_sigla = (
                    r.publication.ppg.sigla if r.publication.ppg.sigla else "N/A"
                )
                regiao = (
                    r.publication.ppg.university.region
                    if r.publication.ppg.university and r.publication.ppg.university.region
                    else "N/A"
                )
                nota = (
                    str(r.publication.ppg.nota_capes)
                    if r.publication.ppg.nota_capes
                    else "N/A"
                )

                if group_by == "regiao":
                    group_key = regiao
                    full_name = f"Região {regiao}" if regiao != "N/A" else "Região Desconhecida"
                elif group_by == "nota":
                    group_key = f"Nota {nota}" if nota != "N/A" else "Sem Nota"
                    full_name = f"Programas Nota CAPES {nota}" if nota != "N/A" else "Sem Nota CAPES"
                else:  # "ppg"
                    group_key = f"{ppg_sigla}/{uni_name}"
                    full_name = r.publication.ppg.nome_programa

                if group_key not in group_vectors:
                    group_vectors[group_key] = []
                    group_info[group_key] = {
                        "name": group_key,
                        "full_name": full_name,
                        "group": uni_name if group_by == "ppg" else (regiao if group_by == "regiao" else nota),
                        "nota": nota,
                        "regiao": regiao,
                    }
                group_vectors[group_key].append(v)
            except:
                continue

    import numpy as np
    from sklearn.metrics.pairwise import cosine_similarity

    centroids = []
    group_names = []
    group_sizes = []

    sorted_group_keys = sorted(group_vectors.keys())

    for key in sorted_group_keys:
        vectors = group_vectors[key]
        X = np.array(vectors)
        centroid = np.mean(X, axis=0)
        centroids.append(centroid)
        group_names.append(key)
        group_sizes.append(len(vectors))

    if not centroids:
        return {"nodes": [], "links": [], "matrix": [], "labels": []}

    centroids_matrix = np.array(centroids)
    sim_matrix = cosine_similarity(centroids_matrix)

    nodes = []
    for i, name in enumerate(group_names):
        nodes.append(
            {
                "id": name,
                "name": name,
                "full_name": group_info[name]["full_name"],
                "group": group_info[name]["group"],
                "count": group_sizes[i],
                "val": max(2, np.log(group_sizes[i] + 1) * 3),
                "nota": group_info[name]["nota"],
                "regiao": group_info[name]["regiao"],
            }
        )

    links = []
    if group_by == "ppg":
        # Para cada PPG, conectar com os 3 PPGs mais similares (Direcionado k-NN, k=3)
        n = len(group_names)
        for i in range(n):
            similarities = []
            for j in range(n):
                if i != j:
                    similarities.append((float(sim_matrix[i][j]), j))
            
            # Ordena por similaridade decrescente e pega os 3 mais similares
            similarities.sort(key=lambda x: x[0], reverse=True)
            top_3 = similarities[:3]
            
            for sim, j in top_3:
                links.append(
                    {
                        "source": group_names[i],
                        "target": group_names[j],
                        "weight": sim
                    }
                )
    else:
        # Para agrupamentos macro (Região e Nota), mantém conexões completas
        for i in range(len(group_names)):
            for j in range(i + 1, len(group_names)):
                sim = float(sim_matrix[i][j])
                links.append(
                    {"source": group_names[i], "target": group_names[j], "weight": sim}
                )

    return {
        "nodes": nodes,
        "links": links,
        "matrix": sim_matrix.tolist(),
        "labels": group_names,
    }


@app.get("/analytics/vectorization")
def get_vectorization_summary(
    skip: int = 0,
    limit: int = 50,
    dataset: str = "completo",
    db: Session = Depends(get_db),
):
    model_cls = (
        models.PublicationEmbeddingReduzido
        if dataset in ("reduzido", "pares")
        else models.PublicationEmbedding
    )
    total_embeddings = db.query(model_cls).count()
    sample = (
        db.query(model_cls)
        .options(joinedload(model_cls.publication))
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "total": total_embeddings,
        "sample": [
            {
                "id": s.id,
                "publication_id": s.publication_id,
                "titulo": s.publication.titulo if s.publication else "N/A",
                "tipo_documento": s.publication.tipo_documento
                if s.publication
                else "N/A",
                "texto_concatenado": s.texto_concatenado[:200] + "...",
                "tokenizacao": s.tokenizacao[:200] + "...",
                "lematizacao": s.lematizacao,
                "similaridade": s.similaridade_cos_tf_idf_2gram
                if dataset == "pares"
                else s.similaridade_cos_tf_idf,
                "coordenadas": s.coordenadas_tf_idf_2gram
                if dataset == "pares"
                else s.coordenadas_tf_idf,
                "similaridade_ia": s.similaridade_cos_embeddings_ia,
                "coordenadas_ia": s.coordenadas_embeddings_ia,
            }
            for s in sample
        ],
    }


# --- TOPOLOGY ANALYTICS ENDPOINTS ---


@app.get("/analytics/topology/summary")
@topology_cached
def get_topology_summary(
    engine: str = "ai",
    dataset: str = "completo",
    k: int = Query(10, ge=1, le=50),
    threshold_method: str = Query("mean", pattern="^(mean|median)$"),
    university: Optional[str] = None,
    ppg: Optional[str] = None,
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Retorna o resumo global da análise topológica do campo (médias, contagem dos 4 quadrantes e limiares).
    """
    return topology_service.get_topology_summary(
        db, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method, university=university, ppg=ppg
    )


@app.get("/analytics/topology/documents")
@topology_cached
def get_topology_documents(
    engine: str = "ai",
    dataset: str = "completo",
    k: int = Query(10, ge=1, le=50),
    threshold_method: str = Query("mean", pattern="^(mean|median)$"),
    university: Optional[str] = None,
    ppg: Optional[str] = None,
    skip: int = 0,
    limit: int = 10000,
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Retorna a lista de publicações enriquecida com métricas topológicas.
    """
    topo_data = topology_service.get_topology_data(
        db, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method, university=university, ppg=ppg
    )
    metadata = topo_data["metadata"]
    total = len(metadata)
    sliced = metadata[skip:] if limit >= 10000 or limit <= 0 else metadata[skip : skip + limit]
    return {"total": total, "data": sliced}


@app.get("/analytics/topology/groups")
@topology_cached
def get_topology_groups(
    group_by: str = "ppg",
    engine: str = "ai",
    dataset: str = "completo",
    k: int = Query(10, ge=1, le=50),
    threshold_method: str = Query("mean", pattern="^(mean|median)$"),
    university: Optional[str] = None,
    ppg: Optional[str] = None,
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Retorna as métricas topológicas agregadas por PPG, Região ou Nota CAPES.
    """
    return topology_service.get_topology_groups(
        db,
        group_by=group_by,
        engine=engine,
        dataset=dataset,
        k=k,
        threshold_method=threshold_method,
        university=university,
        ppg=ppg,
    )


@app.get("/analytics/topology/robustness")
@topology_cached
def get_topology_robustness(
    balance_by: str = "ppg",
    engine: str = "ai",
    dataset: str = "completo",
    k: int = Query(10, ge=1, le=50),
    threshold_method: str = Query("mean", pattern="^(mean|median)$"),
    university: Optional[str] = None,
    ppg: Optional[str] = None,
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Retorna a análise de robustez comparando a Estrutura Observada com a Estrutura Balanceada.
    """
    return topology_service.get_topology_robustness(
        db,
        balance_by=balance_by,
        engine=engine,
        dataset=dataset,
        k=k,
        threshold_method=threshold_method,
        university=university,
        ppg=ppg,
    )


@app.get("/analytics/topology/robustness/multicriteria")
@topology_cached
def get_topology_robustness_multicriteria(
    engine: str = "ai",
    dataset: str = "completo",
    k: int = Query(10, ge=1, le=50),
    threshold_method: str = Query("mean", pattern="^(mean|median)$"),
    university: Optional[str] = None,
    ppg: Optional[str] = None,
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Retorna a análise de robustez sintética comparando simultaneamente PPG, Região Geográfica e Nota CAPES.
    """
    return topology_service.get_topology_robustness_multicriteria(
        db,
        engine=engine,
        dataset=dataset,
        k=k,
        threshold_method=threshold_method,
        university=university,
        ppg=ppg,
    )


@app.get("/analytics/topology/full")
@topology_cached
def get_topology_full(
    engine: str = Query("ai", pattern="^(ai|tfidf)$"),
    dataset: str = Query("completo", pattern="^(completo|reduzido|pares)$"),
    k: int = Query(10, ge=1, le=50),
    threshold_method: str = Query("mean", pattern="^(mean|median)$"),
    university: Optional[str] = None,
    ppg: Optional[str] = None,
    group_by: str = Query("ppg", pattern="^(ppg|regiao|nota)$"),
    include_groups: bool = Query(True),
    include_robustness: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: int = Query(10000, ge=1, le=10000),
    response: Response = None,
    db: Session = Depends(get_db),
):
    """
    Endpoint unificado topologia: 1× pipeline get_topology_data e deriva summary/documents/groups/robustness.
    Substitui 2-3 RTTs de Topologia.jsx (summary+documents, groups+documents, multicriteria 3×) por 1 RTT.
    Mantém compatibilidade: summary/documents/groups/robustness legados continuam cacheados.
    """
    from datetime import datetime, timezone

    topo = topology_service.get_topology_data(
        db, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method, university=university, ppg=ppg
    )
    summary = topology_service.get_topology_summary_from_data(topo, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method)
    metadata = topo.get("metadata", [])
    total = len(metadata)
    if limit <= 0 or limit >= 10000:
        sliced = metadata[skip:] if skip else metadata
    else:
        sliced = metadata[skip : skip + limit]
    groups = []
    if include_groups:
        # Nota: group_by mapeia 1:1 com subTab (ppg/regiao/nota)
        groups = topology_service.get_topology_groups_from_data(topo, group_by=group_by, threshold_method=threshold_method)
    robustness = None
    if include_robustness:
        robustness = topology_service.get_topology_robustness_multicriteria_from_data(topo)

    return {
        "meta": {
            "engine": engine,
            "dataset": dataset,
            "k": k,
            "threshold_method": threshold_method,
            "university": university,
            "ppg": ppg,
            "group_by": group_by,
            "include_groups": include_groups,
            "include_robustness": include_robustness,
            "skip": skip,
            "limit": limit,
            "total_documents": total,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
        "summary": summary,
        "documents": {"total": total, "data": sliced},
        "groups": groups,
        "thresholds": topo.get("thresholds", {}),
        "robustness": robustness,
    }


# --- ADMIN ENDPOINTS ---


@app.post("/admin/scraping/run", dependencies=[Depends(require_admin)])
async def run_scraping(
    background_tasks: BackgroundTasks, db: Session = Depends(connection.get_db)
):
    # Em um cenário real, dispararíamos os scrapers aqui
    # admin_tasks.run_scraping_task(db)
    return {"message": "Tarefa de scraping adicionada à fila (simulado)."}


@app.post("/admin/embeddings/batch/start", dependencies=[Depends(require_admin)])
def start_embeddings_batch(
    university: Optional[str] = None,
    limit: Optional[int] = None,
    mode: str = "completo",
    db: Session = Depends(connection.get_db),
):
    return admin_tasks.start_openai_batch(
        db, university_name=university, limit=limit, mode=mode
    )


@app.post("/admin/embeddings/batch/collect", dependencies=[Depends(require_admin)])
def collect_embeddings_batch(
    db: Session = Depends(connection.get_db),
    batch_id: str = None,
    mode: Optional[str] = None,
    batch_job_id: Optional[int] = None,
):
    result = admin_tasks.collect_openai_batch(
        db, batch_id, mode=mode, batch_job_id=batch_job_id
    )
    # Invalida caches vetoriais — embeddings/coord mudaram
    try:
        invalidate_all()
        warm_topology_cache_async()
    except Exception:
        pass
    return result


@app.get("/admin/embeddings/batch/status", dependencies=[Depends(require_admin)])
def check_embeddings_batch_status(batch_id: str = None):
    return admin_tasks.get_batch_status(batch_id)


@app.post(
    "/admin/embeddings/batch/process-analytics", dependencies=[Depends(require_admin)]
)
def process_ai_analytics(
    mode: Optional[str] = None, db: Session = Depends(connection.get_db)
):
    result = admin_tasks.calculate_ai_analytics(db, mode=mode)
    try:
        invalidate_all()
        warm_topology_cache_async()
    except Exception:
        pass
    return result


@app.get("/admin/cache/stats", dependencies=[Depends(require_admin)])
def admin_cache_stats():
    return get_cache_stats()


@app.post("/admin/cache/invalidate", dependencies=[Depends(require_admin)])
def admin_cache_invalidate(domain: str = Query("all", pattern="^(all|topology|analytics)$")):
    if domain == "topology":
        invalidate_topology()
    elif domain == "analytics":
        invalidate_analytics()
    else:
        invalidate_all()
    if domain in ("topology", "all"):
        warm_topology_cache_async()
    return {"status": "invalidated", "domain": domain}


# --- CITATIONS MODULE ENDPOINTS ---


class ResolveConflictDTO(BaseModel):
    reference_id: int
    author_id: int  # qual autor da referência está em conflito
    action: str  # "associate" | "create_new" | "keep_current"
    candidate_author_id: Optional[int] = None
    new_author_name: Optional[str] = None
    auto_resolve_alias: bool = False
    apply_to_all_pending: bool = False


class ConflictResolutionPreviewDTO(BaseModel):
    reference_id: int
    author_id: int


class OpenAlexEvidenceDTO(BaseModel):
    reference_id: int


class OpenAlexBatchDTO(BaseModel):
    reference_ids: list[int]


class AuthorMergeDTO(BaseModel):
    keep_id: int
    merge_id: int
    create_alias: bool = True


@app.post("/api/citations/extract-pagedetect", dependencies=[Depends(require_admin)])
def extract_pagedetect(limit: Optional[int] = None, db: Session = Depends(get_db)):
    """
    Fase 1: Dispara o pipeline OpenAI Batch de identificação da faixa de páginas bibliográficas via gpt-5.4-nano.
    """
    return citation_parser.start_page_detection_pipeline(db, limit=limit)


@app.post(
    "/api/citations/collect-citation-detection", dependencies=[Depends(require_admin)]
)
def collect_citation_detection(
    text_batch_id: Optional[str] = None,
    vision_batch_id: Optional[str] = None,
    batch_job_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Fase 1 (Coleta Consolidada): Coleta resultados do pipeline de texto E do fallback vision.
    """
    return citation_parser.collect_citation_detection_results(
        db,
        text_batch_id=text_batch_id,
        vision_batch_id=vision_batch_id,
        batch_job_id=batch_job_id,
    )


@app.post("/api/citations/extract-parsing", dependencies=[Depends(require_admin)])
def extract_parsing(db: Session = Depends(get_db)):
    """
    Fase 2: Dispara o pipeline OpenAI Batch para estruturação semântica em blocos de 4 páginas via gpt-5.4-mini.
    """
    return citation_parser.start_citation_parsing_pipeline(db)


@app.post("/api/citations/collect-parsing", dependencies=[Depends(require_admin)])
def collect_parsing(
    batch_job_id: int,
    db: Session = Depends(get_db),
):
    """
    Fase 2 (Coleta): Coleta as citações estruturadas, executa o algoritmo de resolução de entidades e lida com ambiguidades.
    """
    result = citation_parser.collect_citation_parsing_pipeline(db, batch_job_id=batch_job_id)
    if result.get("status") == "success":
        citation_network_service.invalidate_citation_network_cache()
    return result


@app.get("/api/batch-jobs", dependencies=[Depends(require_admin)])
def list_batch_jobs(limit: int = 20, db: Session = Depends(get_db)):
    jobs = crud.get_batch_jobs(db, limit=limit)
    return [
        {
            "id": j.id,
            "openai_batch_id": j.openai_batch_id,
            "job_type": j.job_type,
            "status": j.status,
            "model_used": j.model_used,
            "request_count_total": j.request_count_total,
            "request_count_completed": j.request_count_completed,
            "request_count_failed": j.request_count_failed,
            "batch_file_path": j.batch_file_path,
            "submitted_at": j.submitted_at.isoformat() if j.submitted_at else None,
            "completed_at": j.completed_at.isoformat() if j.completed_at else None,
            "error_message": j.error_message,
        }
        for j in jobs
    ]


@app.post("/api/batch-jobs/check-status", dependencies=[Depends(require_admin)])
def check_batch_job_status(batch_job_id: int, db: Session = Depends(get_db)):
    from .utils.ai_handler import AIHandler

    job_row = (
        db.query(models.BatchJob).filter(models.BatchJob.id == batch_job_id).first()
    )
    if not job_row:
        raise HTTPException(status_code=404, detail="Batch job not found")

    if not job_row.openai_batch_id:
        raise HTTPException(status_code=400, detail="Batch job has no OpenAI batch ID")

    ai = AIHandler()
    try:
        job = ai.client.batches.retrieve(job_row.openai_batch_id)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to query OpenAI: {str(e)}")

    request_counts = job.request_counts
    completed = request_counts.completed if request_counts else 0
    failed = request_counts.failed if request_counts else 0
    total = request_counts.total if request_counts else 0

    if job_row.status != "collected":
        job_row.status = job.status
    job_row.request_count_total = total
    job_row.request_count_completed = completed
    job_row.request_count_failed = failed
    if job.status in ("completed", "failed", "expired", "cancelled"):
        job_row.completed_at = datetime.utcnow()
    if job.status == "failed" and hasattr(job, "errors") and job.errors:
        job_row.error_message = str(job.errors)
    db.commit()
    db.refresh(job_row)

    return {
        "id": job_row.id,
        "openai_batch_id": job_row.openai_batch_id,
        "job_type": job_row.job_type,
        "status": job_row.status,
        "model_used": job_row.model_used,
        "request_count_total": job_row.request_count_total,
        "request_count_completed": job_row.request_count_completed,
        "request_count_failed": job_row.request_count_failed,
        "submitted_at": job_row.submitted_at.isoformat()
        if job_row.submitted_at
        else None,
        "completed_at": job_row.completed_at.isoformat()
        if job_row.completed_at
        else None,
        "error_message": job_row.error_message,
    }


def get_pending_conflict_totals(db: Session):
    pending_references = (
        db.query(models.cited_reference_authors.c.cited_reference_id)
        .filter(models.cited_reference_authors.c.validation_need == 1)
        .distinct()
        .count()
    )
    pending_authors = (
        db.query(func.count())
        .select_from(models.cited_reference_authors)
        .filter(models.cited_reference_authors.c.validation_need == 1)
        .scalar()
        or 0
    )
    return {
        "total": pending_references,
        "total_authors": pending_authors,
    }


@app.get("/api/citations/pending-conflicts", dependencies=[Depends(require_admin)])
def get_pending_conflicts(
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """
    Retorna as citações pendentes de validação manual devido a homônimos ou iniciais parecidas.
    """
    # Pagina primeiro os IDs distintos. A montagem dos candidatos abaixo é a parte
    # mais cara deste endpoint e deve acontecer somente para a página solicitada.
    pending_ref_ids_query = (
        db.query(models.CitedReference.id)
        .join(
            models.cited_reference_authors,
            models.CitedReference.id
            == models.cited_reference_authors.c.cited_reference_id,
        )
        .filter(models.cited_reference_authors.c.validation_need == 1)
        .distinct()
    )
    totals = get_pending_conflict_totals(db)
    pending_ref_ids = [
        reference_id
        for (reference_id,) in (
            pending_ref_ids_query.order_by(models.CitedReference.id)
            .offset(skip)
            .limit(limit)
            .all()
        )
    ]

    if not pending_ref_ids:
        return {"items": [], **totals}

    pending_refs = (
        db.query(models.CitedReference)
        .options(
            joinedload(models.CitedReference.authors),
            joinedload(models.CitedReference.publication),
        )
        .filter(models.CitedReference.id.in_(pending_ref_ids))
        .order_by(models.CitedReference.id)
        .all()
    )

    results = []
    for ref in pending_refs:
        # Quais autores desta referência estão pendentes de validação
        pending_author_ids = {
            row["canonical_author_id"] for row in db.execute(
                select(models.cited_reference_authors.c.canonical_author_id).where(
                    models.cited_reference_authors.c.cited_reference_id == ref.id,
                    models.cited_reference_authors.c.validation_need == 1,
                )
            ).mappings().all()
        }

        authors_grouped = []
        # Verifica cada autor pendente da referência para ambiguidade
        for author in ref.authors:
            if author.id not in pending_author_ids:
                continue
            name = author.canonical_name.upper()

            # Extrai sobrenome e inicial: divide na última vírgula
            comma_idx = name.rfind(",")
            if comma_idx == -1:
                # Sem vírgula — pega a primeira palavra como sobrenome
                parts = name.split(None, 1)
                if len(parts) < 2:
                    continue
                surname = parts[0].strip()
                initial = parts[1][0] if parts[1] else ""
            else:
                surname = name[:comma_idx].strip()
                after_comma = name[comma_idx + 1:].strip()
                initial = after_comma[0] if after_comma else ""

            if not surname or not initial:
                continue

            author_candidates = []
            all_authors = (
                db.query(models.CanonicalAuthor)
                .filter(
                    models.CanonicalAuthor.canonical_name.like(f"{surname}%,%")
                )
                .all()
            )
            for c in all_authors:
                c_upper = c.canonical_name.upper()
                c_comma = c_upper.rfind(",")
                if c_comma == -1:
                    c_parts = c_upper.split(None, 1)
                    if len(c_parts) < 2:
                        continue
                    c_surname = c_parts[0].strip()
                    c_initial = c_parts[1][0] if c_parts[1] else ""
                else:
                    c_surname = c_upper[:c_comma].strip()
                    c_after = c_upper[c_comma + 1:].strip()
                    c_initial = c_after[0] if c_after else ""

                # Descarta o próprio autor de teste da citação
                if (
                    c_surname == surname
                    and c_initial == initial[0]
                    and c.id != author.id
                ):
                    first_ref = (
                        db.query(models.CitedReference)
                        .join(models.cited_reference_authors)
                        .filter(
                            models.cited_reference_authors.c.canonical_author_id == c.id,
                        )
                        .first()
                    )
                    source_title = first_ref.parsed_title if first_ref else ""
                    author_candidates.append(
                        {
                            "candidate_id": c.id,
                            "candidate_name": c.canonical_name,
                            "source_publication_title": source_title,
                        }
                    )

            authors_grouped.append(
                {
                    "author_id": author.id,
                    "author_name": author.canonical_name,
                    "candidates": author_candidates,
                }
            )

        if authors_grouped:
            results.append(
                {
                    "id": ref.id,
                    "raw_text": ref.raw_text,
                    "parsed_title": ref.parsed_title,
                    "parsed_year": ref.parsed_year,
                    "publication_type": ref.publication_type,
                    "university": ref.university,
                    "publication_id": ref.publication_id,
                    "publication_title": ref.publication.titulo
                    if ref.publication
                    else "N/A",
                    "authors": authors_grouped,
                }
            )
    return {"items": results, **totals}


def get_pending_author_links(db: Session, author_id: int):
    return db.execute(
        select(models.cited_reference_authors).where(
            models.cited_reference_authors.c.canonical_author_id == author_id,
            models.cited_reference_authors.c.validation_need == 1,
        )
    ).mappings().all()


def delete_orphaned_provisional(db: Session, author_id: int) -> None:
    """
    Remove um autor provisório de curadoria quando ele não possui mais vínculos
    em cited_reference_authors (órfão). Provisórios aprovados (keep_current) ou
    ainda com vínculos restantes não são removidos.
    """
    remaining_links = (
        db.query(models.cited_reference_authors)
        .filter(models.cited_reference_authors.c.canonical_author_id == author_id)
        .count()
    )
    if remaining_links == 0:
        db.execute(
            delete(models.CanonicalAuthor).where(models.CanonicalAuthor.id == author_id)
        )
        db.flush()


def delete_orphaned_provisional(db: Session, author_id: int) -> None:
    """
    Remove um autor provisório de curadoria quando ele não possui mais vínculos
    em cited_reference_authors (órfão). Provisórios aprovados (keep_current) ou
    ainda com vínculos restantes não são removidos.
    """
    remaining_links = (
        db.query(models.cited_reference_authors)
        .filter(models.cited_reference_authors.c.canonical_author_id == author_id)
        .count()
    )
    if remaining_links == 0:
        db.execute(
            delete(models.CanonicalAuthor).where(models.CanonicalAuthor.id == author_id)
        )
        db.flush()


@app.get("/api/citations/openalex-evidence/{reference_id}", dependencies=[Depends(require_admin)])
def get_openalex_evidence(reference_id: int, db: Session = Depends(get_db)):
    """
    Evidência OpenAlex 2.0 (obra-primeiro) para uma CitedReference âncora.
    Retorna HIGH apenas com normalize_title exato + year exato + 1:1 surname+initial+ordem. Sem escrita.
    Propaga 429 com Retry-After quando a quota OpenAlex esgota (sem cachear).
    """
    from fastapi.responses import JSONResponse
    from .utils import openalex_service
    from .utils.openalex_client import OpenAlexConfigError

    try:
        ev = openalex_service.evidence_for_reference(db, reference_id, use_cache=True)
    except OpenAlexConfigError as e:
        raise HTTPException(status_code=500, detail=str(e))
    if ev.get("reason") == "rate_limited":
        return JSONResponse(
            status_code=429,
            content=ev,
            headers={"Retry-After": str(ev.get("retry_after", 60))},
        )
    return ev


@app.post("/api/citations/openalex-evidence/batch", dependencies=[Depends(require_admin)])
def batch_openalex_evidence(dto: OpenAlexBatchDTO, db: Session = Depends(get_db)):
    """
    Lote de evidências 2.0 para a página atual de curadoria (evita N+1).
    Em 429 aborta o restante do lote sem cachear e retorna rate_limited com Retry-After.
    """
    from fastapi.responses import JSONResponse
    from .utils import openalex_service
    from .utils.openalex_client import OpenAlexConfigError

    out: dict = {}
    rate_limited_after: Optional[int] = None
    retry_after_val: Optional[int] = None

    ids = (dto.reference_ids or [])[:50]
    for idx, rid in enumerate(ids):
        # após um 429, não queima quota do restante
        if rate_limited_after is not None:
            out[str(rid)] = {"confidence": "NO_MATCH", "reason": "rate_limited", "retry_after": retry_after_val, "cache_hit": False}
            continue
        try:
            ev = openalex_service.evidence_for_reference(db, int(rid), use_cache=True)
        except OpenAlexConfigError as e:
            raise HTTPException(status_code=500, detail=str(e))
        except Exception as e:
            ev = {"confidence": "NO_MATCH", "reason": f"error: {e}"}
        out[str(rid)] = ev
        if ev.get("reason") == "rate_limited":
            rate_limited_after = idx
            retry_after_val = int(ev.get("retry_after", 60))

    if rate_limited_after is not None:
        return JSONResponse(
            status_code=429,
            content={"results": out, "rate_limited": True, "retry_after": retry_after_val, "rate_limited_at_index": rate_limited_after},
            headers={"Retry-After": str(retry_after_val or 60)},
        )
    return out


@app.get("/api/citations/openalex-expansion/{reference_id}", dependencies=[Depends(require_admin)])
def get_openalex_expansion(reference_id: int, db: Session = Depends(get_db)):
    """
    Expansão 2.1: âncora HIGH -> works(A123) -> sugestões agrupadas por título+ano HIGH.
    Pivô continua sendo título+ano, não a string abreviada.
    """
    from fastapi.responses import JSONResponse
    from .utils import openalex_service
    from .utils.openalex_client import OpenAlexConfigError

    try:
        ev = openalex_service.expansion_for_anchor(db, reference_id, use_cache=True)
    except OpenAlexConfigError as e:
        raise HTTPException(status_code=500, detail=str(e))
    if ev.get("reason") == "rate_limited" or (isinstance(ev.get("anchor"), dict) and ev["anchor"].get("reason") == "rate_limited"):
        retry = ev.get("retry_after") or (ev.get("anchor") or {}).get("retry_after") or 60
        return JSONResponse(status_code=429, content=ev, headers={"Retry-After": str(retry)})
    return ev


@app.post("/api/citations/resolve-conflict-preview", dependencies=[Depends(require_admin)])
def preview_conflict_resolution(
    dto: ConflictResolutionPreviewDTO, db: Session = Depends(get_db)
):
    """
    Retorna a quantidade de vínculos pendentes que uma resolução em lote afetará.
    """
    current_link = db.execute(
        select(models.cited_reference_authors).where(
            models.cited_reference_authors.c.cited_reference_id == dto.reference_id,
            models.cited_reference_authors.c.canonical_author_id == dto.author_id,
            models.cited_reference_authors.c.validation_need == 1,
        )
    ).mappings().first()
    if not current_link:
        raise HTTPException(
            status_code=404,
            detail="Vínculo pendente do autor não encontrado na referência.",
        )

    return {
        "pending_links": len(get_pending_author_links(db, dto.author_id)),
    }


@app.post("/api/citations/resolve-conflict", dependencies=[Depends(require_admin)])
def resolve_conflict(dto: ResolveConflictDTO, db: Session = Depends(get_db)):
    """
    Curadoria manual de homônimos de autor citado.
    """
    ref = (
        db.query(models.CitedReference)
        .filter(models.CitedReference.id == dto.reference_id)
        .first()
    )
    if not ref:
        raise HTTPException(status_code=404, detail="Referência citada não encontrada.")

    # Encontra o autor específico na referência
    author_to_resolve = None
    for author in ref.authors:
        if author.id == dto.author_id:
            author_to_resolve = author
            break

    if not author_to_resolve:
        raise HTTPException(
            status_code=404,
            detail="Autor não encontrado na referência.",
        )

    resolved_links = 1
    pending_links_for_batch = []
    if dto.apply_to_all_pending and dto.action in {"create_new", "keep_current"}:
        pending_links_for_batch = get_pending_author_links(db, dto.author_id)
        if not pending_links_for_batch:
            raise HTTPException(
                status_code=409,
                detail="Não há mais vínculos pendentes para resolver em lote.",
            )
        resolved_links = len(pending_links_for_batch)

    if dto.action == "associate":
        if not dto.candidate_author_id:
            raise HTTPException(
                status_code=400,
                detail="candidate_author_id é necessário para associar.",
            )
        candidate = (
            db.query(models.CanonicalAuthor)
            .filter(models.CanonicalAuthor.id == dto.candidate_author_id)
            .first()
        )
        if not candidate:
            raise HTTPException(
                status_code=404, detail="Autor candidato não encontrado."
            )

        # Atualiza a linha na tabela associativa PRIMEIRO (Core), antes de tocar na relationship ORM
        old_link = db.execute(
            select(models.cited_reference_authors).where(
                models.cited_reference_authors.c.cited_reference_id == dto.reference_id,
                models.cited_reference_authors.c.canonical_author_id == dto.author_id,
            )
        ).mappings().first()
        old_ordem = old_link["ordem"] if old_link else None
        db.execute(
            delete(models.cited_reference_authors).where(
                models.cited_reference_authors.c.cited_reference_id == dto.reference_id,
                models.cited_reference_authors.c.canonical_author_id == dto.author_id,
            )
        )
        db.execute(
            insert(models.cited_reference_authors).values(
                cited_reference_id=dto.reference_id,
                canonical_author_id=candidate.id,
                ordem=old_ordem,
                validation_need=0,
            )
        )
        db.flush()

        # Agora sincroniza a relationship ORM
        db.refresh(ref)

        # Remove o autor antigo da referência e adiciona o novo
        if author_to_resolve in ref.authors:
            ref.authors.remove(author_to_resolve)
        if candidate not in ref.authors:
            ref.authors.append(candidate)

        # Cria alias apenas se auto_resolve_alias estiver ativo
        if dto.auto_resolve_alias:
            alias_name = author_to_resolve.canonical_name
            existing_alias = (
                db.query(models.AuthorAlias)
                .filter(
                    models.AuthorAlias.canonical_author_id == candidate.id,
                    models.AuthorAlias.alias_name == alias_name,
                )
                .first()
            )
            if not existing_alias:
                try:
                    new_alias = models.AuthorAlias(
                        canonical_author_id=candidate.id, alias_name=alias_name[:100]
                    )
                    db.add(new_alias)
                except Exception:
                    db.rollback()

            # Auto-resolve outros conflitos pendentes com o mesmo autor antigo
            other_pending = db.execute(
                select(models.cited_reference_authors).where(
                    models.cited_reference_authors.c.canonical_author_id == dto.author_id,
                    models.cited_reference_authors.c.validation_need == 1,
                    models.cited_reference_authors.c.cited_reference_id != dto.reference_id,
                )
            ).mappings().all()
            resolved_links += len(other_pending)
            for row in other_pending:
                db.execute(
                    delete(models.cited_reference_authors).where(
                        models.cited_reference_authors.c.cited_reference_id == row["cited_reference_id"],
                        models.cited_reference_authors.c.canonical_author_id == dto.author_id,
                    )
                )
                db.execute(
                    insert(models.cited_reference_authors).values(
                        cited_reference_id=row["cited_reference_id"],
                        canonical_author_id=candidate.id,
                        ordem=row["ordem"],
                        validation_need=0,
                    )
                )

        # Remove o autor provisório se ficou órfão (sem vínculos restantes)
        delete_orphaned_provisional(db, author_to_resolve.id)

    elif dto.action == "create_new":
        if not dto.new_author_name:
            raise HTTPException(
                status_code=400, detail="new_author_name é necessário para criar."
            )

        canonical_name = dto.new_author_name.strip().upper()
        if not canonical_name:
            raise HTTPException(
                status_code=400, detail="new_author_name é necessário para criar."
            )

        existing_author = (
            db.query(models.CanonicalAuthor)
            .filter(models.CanonicalAuthor.canonical_name == canonical_name)
            .first()
        )
        if existing_author:
            raise HTTPException(
                status_code=409,
                detail="Já existe um autor canônico com este nome. Use Mesclar para selecioná-lo.",
            )

        new_author = models.CanonicalAuthor(canonical_name=canonical_name)
        db.add(new_author)
        db.flush()

        links_to_replace = pending_links_for_batch
        if not dto.apply_to_all_pending:
            current_link = db.execute(
                select(models.cited_reference_authors).where(
                    models.cited_reference_authors.c.cited_reference_id == dto.reference_id,
                    models.cited_reference_authors.c.canonical_author_id == dto.author_id,
                )
            ).mappings().first()
            links_to_replace = [current_link] if current_link else []

        for link in links_to_replace:
            db.execute(
                delete(models.cited_reference_authors).where(
                    models.cited_reference_authors.c.cited_reference_id == link["cited_reference_id"],
                    models.cited_reference_authors.c.canonical_author_id == dto.author_id,
                )
            )
            db.execute(
                insert(models.cited_reference_authors).values(
                    cited_reference_id=link["cited_reference_id"],
                    canonical_author_id=new_author.id,
                    ordem=link["ordem"],
                    validation_need=0,
                )
            )
        db.flush()

        # Agora sincroniza a relationship ORM
        db.refresh(ref)

        # Remove o autor antigo e adiciona o novo
        if author_to_resolve in ref.authors:
            ref.authors.remove(author_to_resolve)
        if new_author not in ref.authors:
            ref.authors.append(new_author)

        # Remove o autor provisório se ficou órfão (sem vínculos restantes)
        delete_orphaned_provisional(db, author_to_resolve.id)

    elif dto.action == "keep_current":
        # Atualiza validation_need no vínculo atual ou em todos os pendentes do autor.
        filters = [
            models.cited_reference_authors.c.canonical_author_id == dto.author_id,
        ]
        if dto.apply_to_all_pending:
            filters.append(models.cited_reference_authors.c.validation_need == 1)
        else:
            filters.append(
                models.cited_reference_authors.c.cited_reference_id == dto.reference_id
            )
        db.execute(
            update(models.cited_reference_authors)
            .where(*filters)
            .values(validation_need=0)
        )

    db.commit()
    citation_network_service.invalidate_citation_network_cache()
    return {
        "status": "success",
        "message": "Conflito resolvido com sucesso.",
        "resolved_links": resolved_links,
        **get_pending_conflict_totals(db),
    }


@app.get("/api/citations/authors", dependencies=[Depends(require_admin)])
def list_canonical_authors(
    search: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """
    Lista todos os autores canônicos com contagens de vínculos e aliases.
    """
    query = db.query(models.CanonicalAuthor)
    if search and search.strip():
        query = query.filter(
            models.CanonicalAuthor.canonical_name.ilike(f"%{search.strip()}%")
        )
    total = query.count()
    authors = query.order_by(models.CanonicalAuthor.id).offset(skip).limit(limit).all()

    items = []
    for a in authors:
        link_rows = (
            db.query(
                models.cited_reference_authors.c.cited_reference_id,
                models.cited_reference_authors.c.validation_need,
            )
            .filter(models.cited_reference_authors.c.canonical_author_id == a.id)
            .all()
        )
        aliases = (
            db.query(models.AuthorAlias)
            .filter(models.AuthorAlias.canonical_author_id == a.id)
            .all()
        )
        items.append(
            {
                "id": a.id,
                "canonical_name": a.canonical_name,
                "openalex_author_id": a.openalex_author_id,
                "n_references": len(link_rows),
                "n_pending": sum(1 for r in link_rows if r.validation_need == 1),
                "aliases": [
                    {"id": al.id, "alias_name": al.alias_name} for al in aliases
                ],
            }
        )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@app.get("/api/citations/authors/merge-preview", dependencies=[Depends(require_admin)])
def merge_preview_authors(
    keep_id: int = Query(...),
    merge_ids: str = Query(..., description="IDs dos autores a absorver, separados por vírgula"),
    db: Session = Depends(get_db),
):
    """
    Preview somente-leitura de uma unificação em lote: para cada autor a
    absorver informa vínculos a mover, publicações distintas afetadas,
    aliases, refs em comum (deduplicadas) e bloqueios (OpenAlex / alias).
    """
    try:
        item_ids = [int(v) for v in merge_ids.split(",") if v.strip()]
    except ValueError:
        raise HTTPException(status_code=400, detail="merge_ids inválido.")
    # remove duplicados e o próprio principal
    item_ids = [i for i in dict.fromkeys(item_ids) if i != keep_id]
    if not item_ids:
        raise HTTPException(status_code=400, detail="Nenhum autor para absorver.")
    keep = (
        db.query(models.CanonicalAuthor)
        .filter(models.CanonicalAuthor.id == keep_id)
        .first()
    )
    if not keep:
        raise HTTPException(status_code=404, detail="Autor principal não encontrado.")

    def _publication_ids(ref_ids):
        """IDs distintos de publicações ligadas às referências dadas."""
        pubs = set()
        if not ref_ids:
            return pubs
        direct = db.execute(
            select(models.CitedReference.publication_id).where(
                models.CitedReference.id.in_(ref_ids),
                models.CitedReference.publication_id.is_not(None),
            )
        ).scalars().all()
        pubs.update(direct)
        assoc = db.execute(
            select(models.publication_cited_references.c.publication_id).where(
                models.publication_cited_references.c.cited_reference_id.in_(ref_ids)
            )
        ).scalars().all()
        pubs.update(assoc)
        return pubs

    keep_ref_ids = set(
        db.execute(
            select(models.cited_reference_authors.c.cited_reference_id).where(
                models.cited_reference_authors.c.canonical_author_id == keep.id
            )
        ).scalars().all()
    )

    items = []
    all_pubs = set()
    for item_id in item_ids:
        item = (
            db.query(models.CanonicalAuthor)
            .filter(models.CanonicalAuthor.id == item_id)
            .first()
        )
        if not item:
            raise HTTPException(
                status_code=404, detail=f"Autor a absorver #{item_id} não encontrado."
            )
        ref_ids = set(
            db.execute(
                select(models.cited_reference_authors.c.cited_reference_id).where(
                    models.cited_reference_authors.c.canonical_author_id == item.id
                )
            ).scalars().all()
        )
        pubs = _publication_ids(ref_ids)
        all_pubs.update(pubs)
        n_aliases = (
            db.query(models.AuthorAlias)
            .filter(models.AuthorAlias.canonical_author_id == item.id)
            .count()
        )
        existing_alias = (
            db.query(models.AuthorAlias)
            .filter(models.AuthorAlias.alias_name == item.canonical_name)
            .first()
        )
        if not existing_alias:
            alias_status = "ok"
        elif existing_alias.canonical_author_id == keep.id:
            alias_status = "already_exists"
        else:
            alias_status = "taken_by_other"
        items.append(
            {
                "id": item.id,
                "canonical_name": item.canonical_name,
                "n_links": len(ref_ids),
                "n_publications": len(pubs),
                "n_aliases": n_aliases,
                "n_overlap": len(ref_ids & keep_ref_ids),
                "alias_status": alias_status,
                "openalex_conflict": bool(
                    keep.openalex_author_id
                    and item.openalex_author_id
                    and keep.openalex_author_id != item.openalex_author_id
                ),
            }
        )
    return {
        "keep": {"id": keep.id, "canonical_name": keep.canonical_name},
        "items": items,
        "totals": {
            "n_items": len(items),
            "n_links": sum(i["n_links"] for i in items),
            "n_publications": len(all_pubs),
            "n_aliases": sum(i["n_aliases"] for i in items),
            "n_overlap": sum(i["n_overlap"] for i in items),
        },
    }


@app.post("/api/citations/authors/merge", dependencies=[Depends(require_admin)])
def merge_canonical_authors(dto: AuthorMergeDTO, db: Session = Depends(get_db)):
    """
    Unifica dois autores canônicos: o autor `merge_id` é absorvido pelo
    `keep_id`. Transfere vínculos e aliases aprovados; opcionalmente cria
    um alias com o nome da variante absorvida. O autor absorvido é removido.
    """
    if dto.keep_id == dto.merge_id:
        raise HTTPException(
            status_code=400, detail="keep_id e merge_id devem ser diferentes."
        )
    keep = (
        db.query(models.CanonicalAuthor)
        .filter(models.CanonicalAuthor.id == dto.keep_id)
        .first()
    )
    merged = (
        db.query(models.CanonicalAuthor)
        .filter(models.CanonicalAuthor.id == dto.merge_id)
        .first()
    )
    if not keep or not merged:
        raise HTTPException(status_code=404, detail="Autor canônico não encontrado.")
    if (
        keep.openalex_author_id
        and merged.openalex_author_id
        and keep.openalex_author_id != merged.openalex_author_id
    ):
        raise HTTPException(
            status_code=409,
            detail="Autores possuem openalex_author_id distintos. "
            "Resolva o vínculo OpenAlex antes de unificar.",
        )

    moved_links = 0
    for row in db.execute(
        select(models.cited_reference_authors).where(
            models.cited_reference_authors.c.canonical_author_id == merged.id
        )
    ).mappings().all():
        existing = db.execute(
            select(models.cited_reference_authors).where(
                models.cited_reference_authors.c.cited_reference_id
                == row["cited_reference_id"],
                models.cited_reference_authors.c.canonical_author_id == keep.id,
            )
        ).mappings().first()
        if existing:
            # vínculo duplicado na mesma referência: mantém aprovado se
            # qualquer um dos lados já estava aprovado
            merged_need = (
                0
                if (existing["validation_need"] == 0 or row["validation_need"] == 0)
                else 1
            )
            db.execute(
                update(models.cited_reference_authors)
                .where(
                    models.cited_reference_authors.c.cited_reference_id
                    == row["cited_reference_id"],
                    models.cited_reference_authors.c.canonical_author_id == keep.id,
                )
                .values(validation_need=merged_need)
            )
        else:
            db.execute(
                insert(models.cited_reference_authors).values(
                    cited_reference_id=row["cited_reference_id"],
                    canonical_author_id=keep.id,
                    ordem=row["ordem"],
                    validation_need=row["validation_need"],
                )
            )
        # conta todo vínculo absorvido: inserido como novo ou consolidado
        # no vínculo já existente (deduplicado, sem perda de aprovação)
        moved_links += 1
        db.execute(
            delete(models.cited_reference_authors).where(
                models.cited_reference_authors.c.cited_reference_id
                == row["cited_reference_id"],
                models.cited_reference_authors.c.canonical_author_id == merged.id,
            )
        )
    db.flush()

    # Absorve aliases aprovados do autor mergeado
    moved_aliases = 0
    for alias in (
        db.query(models.AuthorAlias)
        .filter(models.AuthorAlias.canonical_author_id == merged.id)
        .all()
    ):
        conflict = (
            db.query(models.AuthorAlias)
            .filter(
                models.AuthorAlias.alias_name == alias.alias_name,
                models.AuthorAlias.id != alias.id,
            )
            .first()
        )
        if conflict and conflict.canonical_author_id != keep.id:
            # alias global único já aponta para outro autor: mantém no dono atual
            continue
        if conflict:
            db.delete(alias)
        else:
            alias.canonical_author_id = keep.id
            moved_aliases += 1
    db.flush()

    # Opcionalmente torna a variante mergeada um novo alias do autor mantido
    created_alias = False
    if dto.create_alias:
        existing_alias = (
            db.query(models.AuthorAlias)
            .filter(models.AuthorAlias.alias_name == merged.canonical_name)
            .first()
        )
        if existing_alias and existing_alias.canonical_author_id != keep.id:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail=f"Alias '{merged.canonical_name}' já pertence a outro autor. "
                "Desmarque a criação de alias ou resolva o conflito.",
            )
        if not existing_alias:
            db.add(
                models.AuthorAlias(
                    canonical_author_id=keep.id,
                    alias_name=merged.canonical_name[:100],
                )
            )
            created_alias = True

    if not keep.openalex_author_id and merged.openalex_author_id:
        keep.openalex_author_id = merged.openalex_author_id

    merged_name = merged.canonical_name
    db.delete(merged)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Conflito de unicidade ao unificar autores."
        )
    citation_network_service.invalidate_citation_network_cache()
    return {
        "status": "success",
        "message": f"'{merged_name}' unificado em '{keep.canonical_name}'.",
        "keep_id": keep.id,
        "moved_links": moved_links,
        "moved_aliases": moved_aliases,
        "created_alias": created_alias,
    }


@app.get("/api/citations/list")
def list_citations(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    search_author: Optional[str] = None,
    search_title: Optional[str] = None,
    pub_type: Optional[str] = None,
    year: Optional[int] = None,
    university: Optional[str] = None,
    citing_publication: Optional[str] = None,
    citing_ppg: Optional[str] = None,
    citing_university: Optional[str] = None,
    citing_region: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Busca ocorrências paginadas de citações. ``university`` filtra a instituição
    da obra citada; ``citing_publication`` e os campos ``citing_*`` filtram o
    acervo que a cita.
    """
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
            joinedload(models.CitedReference.authors),
            joinedload(models.Publication.ppg).joinedload(models.PPG.university),
        )
    )

    if search_author and search_author.strip():
        query = query.join(models.CitedReference.authors).filter(
            models.CanonicalAuthor.canonical_name.ilike(f"%{search_author.strip()}%")
        )
    if search_title and search_title.strip():
        query = query.filter(
            models.CitedReference.parsed_title.ilike(f"%{search_title.strip()}%")
        )
    if pub_type and pub_type.strip() and pub_type.lower() != 'all':
        query = query.filter(models.CitedReference.publication_type == pub_type.strip())
    if year:
        query = query.filter(models.CitedReference.parsed_year == year)
    if university and university.strip():
        query = query.filter(
            models.CitedReference.university.ilike(f"%{university.strip()}%")
        )
    if citing_publication and citing_publication.strip():
        query = query.filter(
            models.Publication.titulo.ilike(f"%{citing_publication.strip()}%")
        )
    if citing_ppg or citing_university or citing_region:
        query = query.join(models.Publication.ppg).join(models.PPG.university)
    if citing_ppg and citing_ppg.strip():
        query = query.filter(
            models.PPG.nome_programa.ilike(f"%{citing_ppg.strip()}%")
        )
    if citing_university and citing_university.strip():
        scope = f"%{citing_university.strip()}%"
        query = query.filter(
            or_(
                models.University.name.ilike(scope),
                models.University.acronym.ilike(scope),
            )
        )
    if citing_region and citing_region.strip():
        query = query.filter(
            models.University.region.ilike(f"%{citing_region.strip()}%")
        )

    query = query.distinct()
    total = query.count()
    items = query.order_by(
        models.Publication.id.desc(), models.CitedReference.id.desc()
    ).offset(skip).limit(limit).all()

    result_items = []
    for item, citing_publication in items:
        primary_auth = item.authors[0].canonical_name if item.authors else "N/A"

        result_items.append({
            "id": item.id,
            "raw_text": item.raw_text,
            "parsed_title": item.parsed_title or "N/A",
            "parsed_year": item.parsed_year or "N/A",
            "publication_type": item.publication_type or "Outros",
            "university": item.university or "N/A",
            "validation_status": "approved",
            "publication_title": citing_publication.titulo,
            "authors": [{"id": a.id, "canonical_name": a.canonical_name} for a in item.authors],
            "primary_author": primary_auth,
            "citing_publications": [{"id": citing_publication.id, "titulo": citing_publication.titulo}],
        })

    return {
        "total": total,
        "items": result_items,
    }


@app.get("/api/citations/network")
def get_citation_network(
    network_type: str = Query("publication_reference_bipartite"),
    limit_nodes: int = Query(50, ge=0, le=10000),
    refs_per_pub: int = Query(5, ge=0, le=1000),
    jaccard_threshold: float = Query(0.05, ge=0.0, le=1.0),
    min_co_citation: int = Query(1, ge=1, le=100),
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Gera as redes cientométricas de citações (Bipartida Trabalhos/Referências, Co-citação de Autores,
    Acoplamento Bibliográfico de PPGs, Co-citação de Obras).
    """
    return citation_network_service.build_citation_network(
        db,
        network_type=network_type,
        limit_nodes=limit_nodes,
        refs_per_pub=refs_per_pub,
        jaccard_threshold=jaccard_threshold,
        min_co_citation=min_co_citation,
        ppg=ppg,
        university=university,
        region=region,
        start_year=start_year,
        end_year=end_year,
    )


@app.get("/api/citations/analytics/summary")
def get_citations_analytics_summary(
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Retorna métricas consolidadas sobre idade das referências, tipos de obras citadas e top instituições.
    """
    return crud.get_citations_analytics_summary(
        db,
        ppg=ppg,
        university=university,
        region=region,
        start_year=start_year,
        end_year=end_year,
    )


@app.get("/api/citations/network/export")
def export_citation_network(
    network_type: str = Query("publication_reference_bipartite"),
    format: str = Query("gexf"),
    limit_nodes: int = Query(100, ge=0, le=10000),
    refs_per_pub: int = Query(5, ge=0, le=1000),
    jaccard_threshold: float = Query(0.05, ge=0.0, le=1.0),
    min_co_citation: int = Query(1, ge=1, le=100),
    ppg: Optional[str] = None,
    university: Optional[str] = None,
    region: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Exporta o grafo da rede de citações no formato GEXF (Gephi) ou JSON.
    """
    net_data = citation_network_service.build_citation_network(
        db,
        network_type=network_type,
        limit_nodes=limit_nodes,
        refs_per_pub=refs_per_pub,
        jaccard_threshold=jaccard_threshold,
        min_co_citation=min_co_citation,
        ppg=ppg,
        university=university,
        region=region,
        start_year=start_year,
        end_year=end_year,
    )
    if format == "gexf":
        xml_content = citation_network_service.export_citation_network_gexf(net_data)
        return Response(
            content=xml_content,
            media_type="application/xml",
            headers={"Content-Disposition": f"attachment; filename={network_type}.gexf"},
        )
    return net_data
