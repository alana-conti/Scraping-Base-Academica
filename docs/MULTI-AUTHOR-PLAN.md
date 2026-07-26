# Plano: Multi-Autor para Referências Citadas

## Visão Geral

Suportar múltiplos autores por referência bibliográfica, mantendo single-author para publicações. A LLM já extrai referências na Fase 2 — bastará alterar o prompt para retornar uma lista de autores em vez de uma string única.

---

## 1. Alterações no Modelo de Dados

### 1.1 Nova tabela associativa

```python
# backend/database/models.py

cited_reference_authors = Table(
    "cited_reference_authors",
    Base.metadata,
    Column("cited_reference_id", Integer, ForeignKey("cited_references.id"), primary_key=True),
    Column("canonical_author_id", Integer, ForeignKey("canonical_authors.id"), primary_key=True),
    Column("ordem", Integer, nullable=True),
    Column("validation_need", Integer, nullable=False, default=0),  # 0=aprovado, 1=pendente
)
```

### 1.2 Alterações em `CitedReference`

**Remover:**
```python
canonical_author_id = Column(Integer, ForeignKey("canonical_authors.id"), nullable=True)
canonical_author = relationship("CanonicalAuthor", back_populates="references")
validation_status = Column(String, nullable=False, default="pending")
```

**Adicionar:**
```python
authors = relationship(
    "CanonicalAuthor",
    secondary=cited_reference_authors,
    back_populates="references",
    order_by="cited_reference_authors.c.ordem",
)
```

### 1.3 Alterações em `CanonicalAuthor`

**Remover:**
```python
validation_need = Column(Integer, nullable=False, default=0)
```

**Atualizar relationship:**
```python
# De:
references = relationship("CitedReference", back_populates="canonical_author")

# Para:
references = relationship(
    "CitedReference",
    secondary=cited_reference_authors,
    back_populates="authors",
)
```

### 1.4 Tabela associativa `publication_cited_references` (manter como está)

Já existe e continua válida — liga publicações a referências (N:N).

---

## 2. Alterações no Prompt da Fase 2

### 2.1 Prompt atual (`build_citation_extraction_prompt`)

```python
"- author: O nome do autor principal em caixa alta (ex: 'SOBRENOME, Prenome' ou 'SOBRENOME, P. C.'). Se '__', repita o author anterior."
```

### 2.2 Prompt proposto

```python
"- authors: Lista de autores em caixa alta, na ordem que aparecem na referência.\n"
"  Formato: [\"SOBRENOME, Prenome\", \"OUTRO, Nome\"] \n"
"  Regras:\n"
"  - Separe cada autor individualmente.\n"
"  - Para referências com '__', copie a lista de autores da referência anterior.\n"
"  - Se houver apenas um autor, retorne uma lista com um elemento.\n"
"  - Preserve grafia original (iniciais, abreviações).\n"
"  - Exemplo: SILVA, J. P.; SANTOS, M. → [\"SILVA, J. P.\", \"SANTOS, M.\"]\n"
"  - Exemplo com '&': ALMEIDA, A. and COSTA, B. → [\"ALMEIDA, A.\", \"COSTA, B.\"]\n"
"  - Exemplo sem separador: SOUZA LIMA T → [\"SOUZA, L.\", \"LIMA, T.\"] (se a LLM inferir)\n"
```

### 2.3 Nota sobre referências sem separador claro

Quando os autores **não** estão separados por ponto e vírgula, a LLM deve:
1. Usar padrões de formatação ABNT (vírgula após sobrenome, iniciais maiúsculas)
2. Inferir separação baseada em: mudanças de sobrenome, padrão `SOBRENOME, I.` vs `SOBRENOME, I.`
3. Se não conseguir inferir com confiança, retornar como um único autor (fallback seguro)

---

## 3. Alterações no Schema JSON (Batch Request)

### 3.1 Schema atual

```python
"properties": {
    "raw_text": {"type": ["string", "null"]},
    "author": {"type": ["string", "null"]},  # ← string única
    "title": {"type": ["string", "null"]},
    "year": {"type": ["integer", "null"]},
    "type": {"type": ["string", "null"]},
    "university": {"type": ["string", "null"]},
},
"required": ["raw_text", "author", "title", "year", "type", "university"],
```

### 3.2 Schema proposto

```python
"properties": {
    "raw_text": {"type": ["string", "null"]},
    "authors": {                                         # ← array
        "type": "array",
        "items": {"type": "string"},
    },
    "title": {"type": ["string", "null"]},
    "year": {"type": ["integer", "null"]},
    "type": {"type": ["string", "null"]},
    "university": {"type": ["string", "null"]},
},
"required": ["raw_text", "authors", "title", "year", "type", "university"],
```

---

## 4. Alterações na Resolução de Autores

### 4.1 Função atual `resolve_author_entity`

Retorna `(canonical_author_id, is_ambiguous)` para **um** autor.

### 4.2 Nova função `resolve_authors_entities`

```python
def resolve_authors_entities(
    db: Session, raw_authors: list[str]
) -> tuple[list[int], list[int]]:
    """
    Resolve uma lista de autores para CanonicalAuthor.
    Retorna: (lista_de_ids, lista_de_validation_need)
    
    Cada autor retorna independentemente:
    - author_id: id do CanonicalAuthor resolvido
    - validation_need: 0 (aprovado) | 1 (pendente de curadoria)
    """
    resolved_ids = []
    validation_needs = []

    for raw_author in (raw_authors or []):
        author_id, is_ambiguous = resolve_author_entity(db, raw_author)
        if author_id:
            resolved_ids.append(author_id)
            validation_needs.append(1 if is_ambiguous else 0)

    return resolved_ids, validation_needs
```

A função `resolve_author_entity` continua existindo e sendo usada internamente — é reutilizável.

### 4.3 Prevenção de aliases abreviados (correção de bug)

**Problema:** Nomes abreviados (ex: "CONTI, A.") estavam sendo criados como aliases exclusivos, eliminando ambiguidade para referências futuras.

**Solução:** Nunca criar alias para nomes abreviados. Sempre retornar `ambiguidade=True`.

#### Função auxiliar `is_abbreviated_name`

```python
def is_abbreviated_name(name: str) -> bool:
    """
    Verifica se o nome contém apenas iniciais (abreviado).
    Exemplos: "CONTI, A." → True, "CONTI, Alana" → False
    """
    if not name or "," not in name:
        return False

    parts = name.split(",", 1)
    if len(parts) < 2:
        return False

    prenome = parts[1].strip()
    # Se o prenome é só inicial(is) com ou sem ponto, é abreviado
    return bool(re.match(r"^[A-Z]\.?\s*([A-Z]\.?\s*)*$", prenome))
```

#### Alterações na `resolve_author_entity`

**Etapa 2 (busca de aliases):** Nomes abreviados nunca são resolvidos por alias.

```python
# 2. Verifica correspondência em Aliases
# Nomes abreviados nunca devem ser resolvidos por alias
if not is_abbreviated_name(raw_author):
    alias = (
        db.query(models.AuthorAlias)
        .filter(models.AuthorAlias.alias_name == raw_author.strip())
        .first()
    )
    if alias:
        return alias.canonical_author_id, False
```

**Etapa 3 (ambiguidade):** Só cria alias para nomes completos.

```python
elif len(matching_candidates) == 1:
    chosen = matching_candidates[0]
    # Só cria alias se NÃO for nome abreviado
    if not is_abbreviated_name(raw_author):
        try:
            new_alias = models.AuthorAlias(
                canonical_author_id=chosen.id, alias_name=raw_author.strip()
            )
            db.add(new_alias)
            db.commit()
        except Exception:
            db.rollback()
    # Nomes abreviados sempre retornam ambiguidade=True
    return chosen.id, is_abbreviated_name(raw_author)
```

#### Comportamento após correção

| Nome | Cria alias? | Retorna ambiguidade? | Justificativa |
|---|---|---|---|
| `CONTI, Alana` | Sim | Não | Nome completo, identificador único |
| `CONTI, A.` | **Não** | **Sim** | Inicial abreviada, sempre ambíguo |
| `CONTI, A. C.` | **Não** | **Sim** | Iniciais abreviadas, sempre ambíguo |
| `SILVA, João Pedro` | Sim | Não | Nome completo |
| `SILVA, J. P.` | **Não** | **Sim** | Iniciais abreviadas |

#### Cenário corrigido

```
1ª vez: "CONTI, A." → 2 candidatos → escolhe Alana → SEM alias → status=pending
2ª vez: "CONTI, A." → 2 candidatos → escolhe Alana → SEM alias → status=pending
                                                                         ↑
                                                          curator decide sempre
```

---

## 5. Alterações na Deduplicação (`find_similar_cited_reference`)

### 5.1 Problema atual

A função usa `canonical_author_id` (singular) para filtrar candidatos. Com múltiplos autores, precisamos de uma estratégia diferente.

### 5.2 Nova lógica de deduplicação

```python
def find_similar_cited_reference(
    db: Session, author_ids: list[int], parsed_title: str, parsed_year: int
) -> Optional[CitedReference]:
    """
    Busca referência similar para deduplicação.
    Estratégia:
    1. Se há título normalizado: busca por título + ano (mais restritivo)
    2. Se há apenas autores: busca por conjunto de autores
    3. Fallback: retorna None
    """
    if not parsed_title and not author_ids:
        return None

    # Estratégia 1: Título + ano (mais confiável)
    if parsed_title:
        normalized = normalize_title(parsed_title)
        query = db.query(models.CitedReference).filter(
            models.CitedReference.parsed_title.isnot(None)
        )

        if parsed_year:
            query = query.filter(models.CitedReference.parsed_year == parsed_year)

        candidates = query.all()
        for c in candidates:
            if normalize_title(c.parsed_title) == normalized:
                # Verifica se os autores são compatíveis
                if author_ids and c.authors:
                    existing_author_ids = {a.id for a in c.authors}
                    if set(author_ids) == existing_author_ids:
                        return c
                elif not author_ids and not c.authors:
                    return c

    # Estratégia 2: Apenas autores (menos restritivo)
    if author_ids and len(author_ids) >= 2:
        # Busca referências com exatamente o mesmo conjunto de autores
        for ref in db.query(models.CitedReference).all():
            ref_author_ids = {a.id for a in ref.authors}
            if set(author_ids) == ref_author_ids:
                # Verifica ano se disponível
                if parsed_year and ref.parsed_year == parsed_year:
                    return ref
                if not parsed_year and not ref.parsed_year:
                    return ref

    return None
```

### 5.3 Justificativa das estratégias

1. **Título + ano**: Mais confiável para deduplicação. Duas referências com mesmo título e ano são quase certamente a mesma obra.
2. **Conjunto de autores**: Útil quando o título está mal extraído (OCR, formatação). Dois autores idênticos + ano idêntico = mesma referência.
3. **Fallback seguro**: Se nada casar, cria referência nova (evita falsos negativos).

---

## 6. Alterações no Pipeline de Coleta (`collect_citation_parsing_pipeline`)

### 6.1 Código atual (linhas 1372-1406)

```python
for item in structured_block:
    raw_author = item.get("author")
    author_id, is_ambiguous = resolve_author_entity(db, raw_author)

    existing = find_similar_cited_reference(
        db, author_id, item.get("title"), item.get("year")
    )

    if existing:
        link_publication_to_cited_reference(db, pub_id, existing.id)
    else:
        new_ref = models.CitedReference(
            publication_id=pub_id,
            raw_text=raw_text.strip(),
            parsed_title=item.get("title"),
            parsed_year=item.get("year"),
            publication_type=item.get("type", "Outros"),
            university=item.get("university"),
            canonical_author_id=author_id,  # ← singular
            validation_status=validation,
        )
```

### 6.2 Código proposto

```python
for item in structured_block:
    raw_authors = item.get("authors", [])  # ← array
    author_ids, validation_needs = resolve_authors_entities(db, raw_authors)

    existing = find_similar_cited_reference(
        db, author_ids, item.get("title"), item.get("year")
    )

    if existing:
        link_publication_to_cited_reference(db, pub_id, existing.id)
    else:
        new_ref = models.CitedReference(
            publication_id=pub_id,
            raw_text=raw_text.strip(),
            parsed_title=item.get("title"),
            parsed_year=item.get("year"),
            publication_type=item.get("type", "Outros"),
            university=item.get("university"),
            # ← sem validation_status
        )
        db.add(new_ref)
        db.flush()

        # Adiciona autores via tabela associativa (com validation_need individual)
        for idx, (author_id, val_need) in enumerate(zip(author_ids, validation_needs)):
            db.execute(
                models.cited_reference_authors.insert().values(
                    cited_reference_id=new_ref.id,
                    canonical_author_id=author_id,
                    ordem=idx + 1,
                    validation_need=val_need,
                )
            )

        link_publication_to_cited_reference(db, pub_id, new_ref.id)
```

---

## 7. Alterações nas Rotas da API

### 7.1 `GET /api/citations/pending-conflicts` (linha 2021)

**Atual:** Filtra por `validation_status == "pending"` na referência.
**Proposto:** Filta por referências com qualquer autor com `validation_need=1` na tabela associativa.

```python
# Atual
.filter(
    models.CitedReference.validation_status == "pending",
)

# Proposto
.filter(
    models.CitedReferenceAuthor.validation_need == 1,
)
.join(models.CitedReferenceAuthor.cited_reference)
```

### 7.2 `POST /api/citations/resolve-conflict` (linha 2096)

**Atual:** Atualiza `validation_need` no `CanonicalAuthor` e `validation_status` na referência.
**Proposto:** Atualiza `validation_need` na tabela associativa `cited_reference_authors`.

```python
class ResolveConflictDTO(BaseModel):
    reference_id: int
    author_id: int  # ← qual autor da referência está em conflito
    action: str  # "associate" | "create_new" | "keep_current"
    candidate_author_id: Optional[int] = None
    new_author_name: Optional[str] = None
```

**Lógica de resolução:**
```python
# Encontra o link específico na tabela associativa
author_link = (
    db.query(models.CitedReferenceAuthor)
    .filter(
        models.CitedReferenceAuthor.cited_reference_id == dto.reference_id,
        models.CitedReferenceAuthor.canonical_author_id == dto.author_id,
    )
    .first()
)

# Marca como aprovado
author_link.validation_need = 0

# Verifica se todos os autores da referência estão aprovados
all_approved = all(
    link.validation_need == 0
    for link in ref.author_links
)
```

### 7.3 `GET /api/citations/list` (linha 2176)

**Atual:** `author_name: item.canonical_author.canonical_name`
**Proposto:**

```python
"authors": [
    {"id": a.id, "canonical_name": a.canonical_name}
    for a in item.authors
],
"primary_author": item.authors[0].canonical_name if item.authors else "N/A",
```

### 7.4 `GET /api/citations/network` (linha 2240)

**Atual:** Conta `canonical_author_id` por referência.
**Proposto:** Conta cada autor individualmente via tabela associativa.

```python
# Atual
auth_id = r.canonical_author_id

# Proposto
for author in r.authors:
    auth_id = author.id
    author_counts[auth_id] = author_counts.get(auth_id, 0) + 1
```

---

## 8. Migração de Dados

### 8.1 Script de migração

Criar `backend/scripts/migrate_multi_author.py`:

```python
"""
Migração: Suporte multi-autor para referências citadas.

Uso:
    python -m backend.scripts.migrate_multi_author

Esta migração:
1. Cria a tabela cited_reference_authors (com validation_need)
2. Migra dados existentes (canonical_author_id → tabela associativa)
3. Remove validation_status de CitedReference
4. Remove validation_need de CanonicalAuthor
5. Remove a coluna canonical_author_id (APÓS validação)
"""
```

### 8.2 Passos da migração

1. Criar tabela `cited_reference_authors` com coluna `validation_need`
2. Popular com dados de `CitedReference.canonical_author_id` existente (ordem=1, validation_need=0 para todos)
3. Verificar integridade
4. Remover coluna `validation_status` de `CitedReference`
5. Remover coluna `validation_need` de `CanonicalAuthor`
6. **Remover coluna `canonical_author_id`** (só após confirmar que tudo funciona)

### 8.3 Rollback

Manter backup do banco antes da migração. Se algo falhar, restaurar e investigar.

---

## 9. Impacto em Componentes Existentes

| Componente | Impacto | Ação |
|---|---|---|
| `models.py` | Alta | Adicionar tabela com validation_need, remover validation_status de CitedReference, remover validation_need de CanonicalAuthor, alterar relationships |
| `citation_parser.py` | Alta | Prompt, schema, collect, dedup, resolver validation_need por autor |
| `main.py` | Média | Rotas de listagem, conflito, network — usar validation_need da tabela associativa |
| `dtos.py` | Baixa | Adicionar DTO para autores (se necessário) |
| `migrate_cited_references.py` | Baixa | Referência para padrão de migração |
| `frontend` | Média | Adaptar componentes que exibem autores |

---

## 10. Ordem de Implementação

1. **Models** → Criar tabela associativa com validation_need, remover validation_status de CitedReference, remover validation_need de CanonicalAuthor
2. **Migration script** → Criar e testar migração de dados existentes
3. **Prompt** → Alterar `build_citation_extraction_prompt`
4. **Schema** → Atualizar JSON schema no batch file
5. **Author resolution** → Criar `resolve_authors_entities` (retorna validation_need por autor)
6. **Deduplication** → Reescrever `find_similar_cited_reference`
7. **Collect pipeline** → Atualizar `collect_citation_parsing_pipeline`
8. **Routes** → Atualizar endpoints afetados
9. **Frontend** → Adaptar exibição de autores (se necessário)

---

## 11. Riscos e Mitigações

| Risco | Mitigação |
|---|---|
| LLM retorna autores inconsistentes | Validar formato no collect; fallback para string única |
| Migração corrompe dados | Backup + transaction + verify antes de commit |
| Performance da deduplicação | Usar índices; limitar busca por título+ano |
| Frontend quebra | Manter `primary_author` como compatibilidade |
| Referências com 10+ autores | Limitar a 10 autores no prompt |
| validation_need inconsistente | Calcular a partir da tabela associativa, nunca derivar |
