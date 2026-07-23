# Plano de Implementação — Deduplicação de CitedReferences e Tabela N:M

## Problema

Quando múltiplas publicações citam a mesma referência bibliográfica, o sistema cria
`CitedReference` duplicadas (uma por publicação). Isso causa:

1. **Acumulo de conflitos de autor** — cada duplicata gera uma entrada pendente na UI
2. **Resoluções desperdiçadas** — resolver o conflito em uma não afeta as outras
3. **Tabela `cited_references` inflada** — linhas redundantes consumindo espaço e queries
4. **`query.all()` em `CanonicalAuthor`** — não escala conforme a tabela cresce

## Objetivo

- Deduplicar `CitedReference` por similaridade (autor + título + ano)
- Criar tabela associativa N:M `publication_cited_references` para manter vínculo
  de quais publicações citam cada referência
- Otimizar queries de desambiguação

---

## Passo 1 — Criar tabela associativa `publication_cited_references`

**Arquivo:** `backend/database/models.py`

Criar nova model:

```python
publication_cited_references = Table(
    "publication_cited_references",
    Base.metadata,
    Column("publication_id", Integer, ForeignKey("publications.id"), primary_key=True),
    Column("cited_reference_id", Integer, ForeignKey("cited_references.id"), primary_key=True),
)
```

Alterar `CitedReference`:
- Tornar `publication_id` **nullable** (legacy — dados antigos ainda têm o FK)
- Adicionar relationship `publications = relationship("Publication", secondary=publication_cited_references, back_populates="cited_references")`

Alterar `Publication`:
- Adicionar relationship `cited_references_shared = relationship("CitedReference", secondary=publication_cited_references, back_populates="publications")`
- Manter `cited_references` (legacy) para retrocompatibilidade temporária

**Migração de dados existentes:**
- Para cada `CitedReference` com `publication_id` não-nulo, inserir linha na tabela associativa
- Não remover `publication_id` da tabela `cited_references` ainda (manter por segurança)

---

## Passo 2 — Lógica de dedup por similaridade

**Arquivo:** `backend/utils/citation_parser.py`

### Função auxiliar `find_similar_cited_reference`

```python
def find_similar_cited_reference(db, canonical_author_id, parsed_title, parsed_year):
    """
    Busca CitedReference existente com mesmo autor canônico, título e ano.
    Retorna o ID se encontrar, None caso contrário.
    """
```

Critérios de matching:
- `canonical_author_id` exato
- `parsed_title` normalizado (lowercase, strip, remove pontuação extra)
- `parsed_year` exato
- Pelo menos um dos três deve ser não-nulo para considerar match

### Onde aplicar

Na `collect_citation_parsing_pipeline` (L1295-1322), antes de criar `CitedReference`:

```python
# Atual: sempre cria nova
new_ref = models.CitedReference(publication_id=pub_id, ...)

# Novo: verifica duplicata primeiro
existing = find_similar_cited_reference(db, author_id, title, year)
if existing:
    # Só adiciona vínculo na tabela associativa
    link_publication_to_cited_reference(db, pub_id, existing.id)
else:
    # Cria nova + vínculo
    new_ref = models.CitedReference(...)
    db.add(new_ref)
    db.flush()
    link_publication_to_cited_reference(db, pub_id, new_ref.id)
```

---

## Passo 3 — Adaptar `collect_citation_parsing_pipeline`

**Arquivo:** `backend/utils/citation_parser.py` (L1218-1348)

Mudanças:
1. Cada referência processada passa pelo check de dedup (Passo 2)
2. Ao invés de setar `publication_id` direto, usar a tabela associativa
3. Se referência reaproveitada já tem `canonical_author_id` resolvido e
   `validation_status = "approved"`, não criar nova entrada de conflito
4. Atualizar contadores para distinguir "novas refs" vs "refs reaproveitadas"

---

## Passo 4 — Otimizar queries de desambiguação

**Arquivo:** `backend/utils/citation_parser.py`

### `resolve_author_entity` (L622)

Substituir `db.query(models.CanonicalAuthor).all()` (L658) por query filtrada:

```python
# Atual: carrega TODOS os autores em memória
candidates = db.query(models.CanonicalAuthor).all()

# Novo: query filtrada por sobrenome via LIKE
candidates = (
    db.query(models.CanonicalAuthor)
    .filter(models.CanonicalAuthor.canonical_name.like(f"{surname}%,%"))
    .all()
)
```

**Arquivo:** `backend/main.py`

### `get_pending_conflicts` (L1963)

Substituir `db.query(models.CanonicalAuthor).all()` (L1989) pela mesma query filtrada.

Adicionar:

```python
.filter(models.CitedReference.canonical_author_id.isnot(None))
```

### Índice recomendado

```sql
CREATE INDEX idx_canonical_author_name ON canonical_authors(canonical_name);
```

---

## Passo 5 — Atualizar queries existentes

**Arquivo:** `backend/database/crud.py`

Todas as queries que usam `publication.cited_references` precisam ser revisadas:
- Usar `cited_references_shared` (N:M) para dados novos
- Fallback para `cited_references` (legacy) se vazio

**Arquivo:** `backend/main.py`

- `get_pending_conflicts` — usar tabela associativa para mostrar quais pubs citam cada ref
- `list_citations` — adaptar para N:M

---

## Passo 6 — Atualizar UI

**Arquivo:** `frontend/src/pages/AdminControl.jsx`

- Agrupar conflitos por `canonical_author_id` (mostrar 1 card por autor ambíguo, não por referência)
- Mostrar contagem de referências afetadas em cada grupo

**Arquivo:** `frontend/src/pages/Biblioteca.jsx` / `Dashboard.jsx`

- Adaptar exibição de referências para usar a tabela associativa
- Mostrar quais publicações citam cada referência (se aplicável)

---

## Passo 7 — Script de migração de dados

Criar script em `backend/scripts/migrate_cited_references.py`:

1. Criar tabela `publication_cited_references`
2. Para cada `CitedReference` existente com `publication_id`:
   - Inserir linha na tabela associativa
3. Deduplicar `CitedReference` existentes:
   - Agrupar por `canonical_author_id` + `parsed_title` + `parsed_year`
   - Manter a mais antiga, vincular todas as publicações a ela
   - Remover duplicatas
4. Verificar integridade

---

## Ordem de execução

| # | Passo | Dependências | Risco |
|---|-------|-------------|-------|
| 1 | Tabela associativa (models.py) | Nenhuma | Baixo |
| 7 | Script de migração | Passo 1 | Médio |
| 2 | Função de dedup | Nenhuma | Baixo |
| 3 | Adaptar collect_citation_parsing_pipeline | Passos 1, 2 | Médio |
| 4 | Otimizar queries | Nenhuma | Baixo |
| 5 | Atualizar queries existentes | Passo 1 | Médio |
| 6 | Atualizar UI | Passos 1, 3 | Baixa |

---

## Arquivos afetados

| Arquivo | Alterações |
|---------|-----------|
| `backend/database/models.py` | Nova tabela, alterar relationships |
| `backend/utils/citation_parser.py` | Dedup logic, otimizar queries |
| `backend/main.py` | Adaptar queries |
| `backend/database/crud.py` | Adaptar queries para N:M |
| `frontend/src/pages/AdminControl.jsx` | Agrupar conflitos por autor |
| `frontend/src/pages/Biblioteca.jsx` | Adaptar exibição |
| `frontend/src/pages/Dashboard.jsx` | Adaptar exibição |
| `backend/scripts/migrate_cited_references.py` | Novo script de migração |

---

## Pontos de atenção

1. **Retrocompatibilidade** — manter `publication_id` em `CitedReference` durante transição
2. **Dados existentes** — script de migração deve ser testado em staging antes de produção
3. **Dedup não é exata** — `parsed_title` pode variar ligeiramente ("Methodology" vs "methodology")
   Normalização é essencial
4. **Performance** — índice em `canonical_authors.canonical_name` é crítico
5. **UI** — agrupamento por autor muda a UX do card de conflitos
