"""
Cache util para quick win item 1 do BOTTLENECKS.md
- TTLCache in-memory (sem Redis) — suficiente para single-worker uvicorn
- Dois caches por domínio para controle de memória:
  - topology_cache: 64 entradas, TTL 14400s (4 h) — pipelines pesados (k-NN, PCA, KMeans, motion) e Temática;
    vetores mudam raramente e admin batch invalida explicitamente
  - analytics_cache: 256 entradas, TTL 3600s (60 min) — agregações GROUP BY / keywords
  - stats_cache: 32 entradas, TTL 300s (5 min) — GET /stats (3× COUNT(*)); TTL curto
    porque scrapes/scripts (outros processos) mudam totais sem invalidar este processo
- Decorators: @topology_cached / @analytics_cached / @stats_cached
- Exclui `db`, `response`, `current_user` da chave
- Canonicaliza chaves (strip/lower para strings, sorted para listas)
- Flag ENABLE_CACHE via .env
- Invalidação explícita para admin batch
"""
import os
import functools
import hashlib
import json
import inspect
from threading import RLock
from typing import Any, Callable

try:
    from cachetools import TTLCache
except ImportError:
    # Fallback simples se cachetools não instalado (não deve ocorrer em prod após add ao requirements)
    class TTLCache(dict):  # type: ignore
        def __init__(self, maxsize=128, ttl=600):
            super().__init__()
            self.maxsize = maxsize
            self.ttl = ttl

ENABLE_CACHE = os.getenv("ENABLE_CACHE", "true").lower() not in ("false", "0", "no", "off")

# Caches por domínio — tamanhos conservadores para ~114 MB DB (+ ~575 MB vetores no ChromaDB) + 5 MB por entrada típica
# topology: 2*3*7*2≈84 combos sem filtro + filtros por uni/ppg; 64 segura pico ~320 MB
topology_cache = TTLCache(maxsize=64, ttl=14400)  # ~320 MB pico, TTL 4 h (reaquecido pelo _topology_rewarm_loop)
analytics_cache = TTLCache(maxsize=256, ttl=3600)  # agregações pequenas, pode ser maior
stats_cache = TTLCache(maxsize=32, ttl=300)  # /stats: dict minúsculo, TTL 5 min

_cache_lock = RLock()

_EXCLUDE_KEYS = {"db", "response", "current_user", "background_tasks"}

def _canonicalize(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (list, tuple, set)):
        # Para listas de keywords: normaliza cada item e ordena para hit rate
        parts = []
        for v in value:
            if v is None:
                parts.append("")
            elif isinstance(v, str):
                parts.append(v.strip().lower())
            else:
                parts.append(str(v).strip().lower())
        # Ordena para cache hit independente de ordem (exceto quando ordem importa — mas para keywords evolução, ordem não altera agregação)
        parts = sorted(parts)
        return "|".join(parts)
    if isinstance(value, str):
        return value.strip().lower()
    # int, float, etc.
    return str(value).strip().lower()

def _make_key(func_name: str, kwargs: dict) -> str:
    # Filtra chaves excluídas
    filtered = {k: v for k, v in kwargs.items() if k not in _EXCLUDE_KEYS}
    # Também remove `db` se passou como Session posicional via args? Tratamos em wrapper
    if not filtered:
        return func_name
    # Ordena chaves para determinismo
    parts = []
    for k in sorted(filtered.keys()):
        v = _canonicalize(filtered[k])
        parts.append(f"{k}={v}")
    raw = f"{func_name}|" + "|".join(parts)
    # Hash para encurtar chaves muito longas (ex.: lista de 50 keywords)
    if len(raw) > 200:
        h = hashlib.md5(raw.encode()).hexdigest()[:12]
        return f"{func_name}#{h}:{raw[:120]}"
    return raw

def _set_cache_header(bound, value: str):
    try:
        if bound is not None and "response" in bound.arguments:
            resp = bound.arguments["response"]
            # Starlette Response
            if resp is not None and hasattr(resp, "headers"):
                try:
                    resp.headers["X-Cache"] = value
                except Exception:
                    pass
    except Exception:
        pass

def _cached(cache: TTLCache):
    def decorator(func: Callable):
        sig = inspect.signature(func)
        has_response = "response" in sig.parameters
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if not ENABLE_CACHE:
                return func(*args, **kwargs)
            # Bind args/kwargs para chave canônica (inclui posicional, exclui db)
            bound = None
            try:
                bound = sig.bind_partial(*args, **kwargs)
                bound.apply_defaults()
                filtered = {k: v for k, v in bound.arguments.items() if k not in _EXCLUDE_KEYS}
            except Exception:
                # Fallback: usa kwargs puro
                filtered = {k: v for k, v in kwargs.items() if k not in _EXCLUDE_KEYS}
                if not filtered and len(args) > 1:
                    try:
                        param_names = [p for p in sig.parameters if p not in _EXCLUDE_KEYS]
                        for i, val in enumerate(args):
                            if i < len(param_names):
                                pname = param_names[i]
                                if pname not in filtered and pname not in _EXCLUDE_KEYS:
                                    filtered[pname] = val
                    except Exception:
                        pass
            key = _make_key(func.__name__, filtered)
            # Fast path: check hit
            with _cache_lock:
                if key in cache:
                    _set_cache_header(bound, "HIT")
                    return cache[key]
            # Miss
            if has_response and bound is not None and "response" in bound.arguments:
                # Garante header MISS antes de compute (útil se endpoint sobrescrever)
                _set_cache_header(bound, "MISS")
            result = func(*args, **kwargs)
            with _cache_lock:
                if key not in cache:
                    cache[key] = result
                else:
                    # Já preenchido por outra thread — mantém
                    pass
                # HIT para quem acabou de computar? Mantém MISS para primeira, HIT para próximas
                # Aqui retornamos o cache (mesma instância)
                # Se foi MISS, header já está MISS; não sobrescreve para HIT
                return cache[key]
        wrapper.__signature__ = sig
        return wrapper
    return decorator

# Decorators prontos
topology_cached = _cached(topology_cache)
analytics_cached = _cached(analytics_cache)
stats_cached = _cached(stats_cache)

# Alias genérico: usa analytics_cache por default
cached = analytics_cached

def invalidate_topology():
    with _cache_lock:
        topology_cache.clear()

def invalidate_analytics():
    with _cache_lock:
        analytics_cache.clear()

def invalidate_stats():
    with _cache_lock:
        stats_cache.clear()

def invalidate_all():
    invalidate_topology()
    invalidate_analytics()
    invalidate_stats()

def cache_stats():
    with _cache_lock:
        return {
            "enable_cache": ENABLE_CACHE,
            "topology": {"maxsize": topology_cache.maxsize, "ttl": topology_cache.ttl, "currsize": len(topology_cache), "keys": list(topology_cache.keys())[:20]},
            "analytics": {"maxsize": analytics_cache.maxsize, "ttl": analytics_cache.ttl, "currsize": len(analytics_cache), "keys": list(analytics_cache.keys())[:20]},
            "stats": {"maxsize": stats_cache.maxsize, "ttl": stats_cache.ttl, "currsize": len(stats_cache), "keys": list(stats_cache.keys())[:20]},
        }
