# Deduplicação e Desambiguação de Autores Citados

Visão completa do pipeline de reconhecimento, desambiguação e deduplicação de
autores de referências bibliográficas no projeto Scraping-Base-Academica.

---

## Sumário

1. [Visão Geral](#visão-geral)
2. [Modelo de Dados](#modelo-de-dados)
3. [Fluxo do Pipeline](#fluxo-do-pipeline)
4. [Resolução de Autor (`resolve_author_entity`)](#resolução-de-autor)
5. [Deduplicação de Referências](#deduplicação-de-referências)
6. [Curadoria Manual (Frontend)](#curadoria-manual)
7. [Endpoints da API](#endpoints-da-api)
8. [Regras de Negócio](#regras-de-negócio)
9. [Script de Migração](#script-de-migração)

---

## Visão Geral

Quando uma publicação é processada pelo pipeline de extração de referências,
o texto bruto de cada citação é analisado pela OpenAI para extrair campos
estruturados (autor, título, ano, tipo, universidade). O campo de autor vem
em formato ABNT (ex: `CONTI, A.`), e o sistema precisa:

1. **Resolver** o autor para uma entidade canônica (`CanonicalAuthor`)
2. **Detectar ambiguidades** quando iniciais correspondem a múltiplos autores
3. **Deduplicar** referências iguais que aparecem em publicações distintas
4. **Registrar vínculos** N:M entre publicações e referências compartilhadas

---

## Modelo de Dados

```
┌──────────────────┐       ┌──────────────────────┐       ┌──────────────────┐
│   Publication    │       │ publication_cited_    │       │  CitedReference  │
├──────────────────┤       │   references (N:M)   │       ├──────────────────┤
│ id               │──┐    ├──────────────────────┤    ┌──│ id               │
│ titulo           │  └───▶│ publication_id       │    │  │ publication_id   │ (legacy, nullable)
│ ...              │       │ cited_reference_id   │◀───┘  │ raw_text         │
└──────────────────┘       └──────────────────────┘       │ parsed_title     │
                                                          │ parsed_year      │
                                                          │ publication_type │
                                                          │ university       │
                                                          │ canonical_author_id│──┐
                                                          │ validation_status│  │
                                                          └──────────────────┘  │
                                                                                │
┌──────────────────┐       ┌──────────────────────┐                            │
│ CanonicalAuthor  │       │    AuthorAlias       │                            │
├──────────────────┤       ├──────────────────────┤                            │
│ id               │◀──────│ canonical_author_id  │                            │
│ canonical_name   │       │ alias_name           │                            │
│ validation_need  │       └──────────────────────┘                            │
└──────────────────┘◀─────────────────────────────────────────────────────────┘
```

### Tabelas principais

| Tabela | Papel |
|--------|-------|
| `canonical_authors` | Entidade canônica de autor (nome completo normalizado) |
| `author_aliases` | Variações de grafia que apontam para um canonical_author |
| `cited_references` | Referência bibliográfica extraída de uma publicação |
| `publication_cited_references` | Tabela associativa N:M (qual publicação cita qual referência) |

---

## Fluxo do Pipeline

### 1. Fase 1 — Detecção de páginas de referências

O batch da OpenAI identifica em quais páginas do PDF começam as referências.
O resultado popula `pagina_inicio_ref`, `pagina_fim_ref` e muda o status da
publicação para `REFERENCES_PARSING`.

### 2. Fase 2 — Parsing de citações

O batch da OpenAI recebe o texto das páginas de referências e retorna JSON
estruturado com campos: `author`, `title`, `year`, `type`, `university`.

Para cada referência extraída:

```
┌─────────────────────────────────────────────────────────────┐
│  raw_author (ex: "CONTI, A.")                               │
│           │                                                  │
│           ▼                                                  │
│  resolve_author_entity()                                     │
│           │                                                  │
│           ├──▶ Match exato em canonical_authors? → Retorna ID│
│           ├──▶ Match em author_aliases?          → Retorna ID│
│           ├──▶ Iniciais + sobrenome (1 candidato) → Cria alias│
│           ├──▶ Iniciais + sobrenome (N candidatos)→ CONFLITO │
│           └──▶ Nenhum match                        → Cria novo│
│                                                             │
│  find_similar_cited_reference()                              │
│           │                                                  │
│           ├──▶ Mesmo canonical_author_id + título + ano?     │
│           │         → REAPROVEITA referência existente       │
│           └──▶ Sem match → Cria CitedReference nova          │
└─────────────────────────────────────────────────────────────┘
```

### 3. Contadores retornados

- **`success_count`** — referências novas criadas
- **`reused_count`** — referências reaproveitadas (dedup)
- **`ambiguity_count`** — ambiguidades de autor detectadas

---

## Resolução de Autor

A função `resolve_author_entity` (citation_parser.py:622) implementa a
árvore de decisão de desambiguação:

### Passo 1 — Match exato

Busca `canonical_authors` onde `canonical_name == raw_author.strip()`.
Se encontra, retorna o ID sem flag de ambiguidade.

### Passo 2 — Match por alias

Busca `author_aliases` onde `alias_name == raw_author.strip()`.
Se encontra, retorna o `canonical_author_id` associado.

### Passo 3 — Detecção de ambiguidade (iniciais)

Se o nome segue o padrão `SOBRENOME, I.` ou `SOBRENOME, I. I.`:

1. Busca todos os `canonical_authors` cujo nome começa com `SOBRENOME,`
2. Filtra por aqueles cuja primeira letra do prenome bate com a inicial
3. Se **1 candidato**: cria alias e retorna o ID (sem ambiguidade)
4. Se **N candidatos**: marca `validation_need = 1` e retorna com flag `is_ambiguous = True`

### Passo 4 — Criação de novo autor

Se nenhum passo anterior produziu match:
1. Cria novo `CanonicalAuthor` com o nome informado
2. Cria `AuthorAlias` apontando para ele
3. Retorna o novo ID

### Exemplo prático

| Input | Resultado |
|-------|-----------|
| `CONTI, Alana` | Match exato → ID canônico, sem conflito |
| `CONTI, A.` | 1 candidato (CONTI, Alana) → Cria alias, sem conflito |
| `CONTI, A.` | 2+ candidatos (CONTI, Alana + CONTI, Amanda) → **Conflito** |
| `SILVA, João Pedro` | Sem match → Cria novo canonical_author |

---

## Deduplicação de Referências

Antes de criar uma nova `CitedReference`, o sistema verifica se já existe
uma referência equivalente via `find_similar_cited_reference`.

### Critérios de matching

| Critério | Obrigatório | Como compara |
|----------|-------------|--------------|
| `canonical_author_id` | Sim (se informado) | Igualdade exata |
| `parsed_title` | Não | Normalizado: lowercase, sem pontuação, espaços colapsados |
| `parsed_year` | Não | Igualdade exata |

Pelo menos `parsed_title` ou `parsed_year` devem ser não-nulos para considerar match.

### Normalização de título

```python
def normalize_title(title: str) -> str:
    t = title.lower().strip()
    t = re.sub(r"[^\w\s]", "", t)   # remove pontuação
    t = re.sub(r"\s+", " ", t)       # colapsa espaços
    return t
```

Exemplos:
- `"Methodology: A Systematic Review"` → `"methodology a systematic review"`
- `"Machine Learning (2023)"` → `"machine learning 2023"`

### Comportamento

- **Match encontrado**: apenas cria vínculo na tabela `publication_cited_references`
  (a referência já existe no banco)
- **Sem match**: cria `CitedReference` nova + vínculo N:M + cria vínculo legacy em
  `publication_id`

### Tabela associativa N:M

A tabela `publication_cited_references` permite que múltiplas publicações
compartilhem a mesma referência. O campo `publication_id` em `CitedReference`
é mantido como legacy (nullable) para retrocompatibilidade.

---

## Curadoria Manual (Frontend)

A página `AdminControl.jsx` exibe um card "Curadoria de Conflitos e
Iniciais Parecidas" que lista todas as `CitedReference` com
`validation_status = "pending"`.

### Ações disponíveis

| Ação | Descrição | Efeito |
|------|-----------|--------|
| **Mesclar Autor** | Associa a referência a um autor candidato existente | Atualiza `canonical_author_id`, cria alias, marca como `approved` |
| **Criar Novo** | Cria um novo autor canônico com nome completo | Cria `CanonicalAuthor` + `AuthorAlias`, marca como `approved` |
| **Aprovar Atual** | Mantém o autor canônico atual como correto | Marca como `approved`, limpa `validation_need` |

### Fluxo na UI

1. Card carrega conflitos via `GET /api/citations/pending-conflicts`
2. Para cada conflito, exibe: texto bruto, título mapeado, ano/tipo, universidade
3. Mostra o autor canônico atual e candidatos com iniciais idênticas
4. Usuário escolhe uma ação e clica "Resolver"
5. Requisição `POST /api/citations/resolve-conflict` com `reference_id`, `action`,
   `candidate_author_id` ou `new_author_name`

---

## Endpoints da API

### `GET /api/citations/pending-conflicts`

Retorna todas as referências pendentes de validação.

**Query params:** nenhum

**Response:**
```json
[
  {
    "id": 42,
    "raw_text": "CONTI, A. Metodologia...",
    "parsed_title": "Metodologia de Pesquisa",
    "parsed_year": 2023,
    "publication_type": "Dissertação",
    "university": "FURB",
    "publication_id": 15,
    "publication_title": "Análise de Dados...",
    "current_author": {
      "id": 8,
      "canonical_name": "CONTI, Alana"
    },
    "candidates": [
      {"id": 9, "canonical_name": "CONTI, Amanda"}
    ]
  }
]
```

### `POST /api/citations/resolve-conflict`

Resolve um conflito de autor individualmente.

**Body:**
```json
{
  "reference_id": 42,
  "action": "associate",
  "candidate_author_id": 9,
  "new_author_name": null
}
```

**Ações:**
- `associate` — exige `candidate_author_id`
- `create_new` — exige `new_author_name`
- `keep_current` — não exige campos extras

### `GET /api/citations/list`

Lista referências com paginação e filtros. Inclui campo `citing_publications`
com a lista de publicações que compartilham cada referência (via N:M).

**Query params:** `skip`, `limit`, `search_author`, `search_title`, `pub_type`,
`year`, `university`

---

## Regras de Negócio

1. **Um autor canônico = uma pessoa.** O objetivo é consolidar todas as grafias
   de um mesmo autor sob uma única entidade (`canonical_author`).

2. **Iniciais ambíguas → revisão humana.** Se "CONTI, A." pode ser Alana ou
   Amanda, o sistema marca como `pending` e aguarda curadoria manual.

3. **Referência compartilhada = dedup automático.** Se duas publicações citam
   o mesmo artigo (mesmo autor + título + ano), uma única `CitedReference` é
   criada e vinculada a ambas via tabela N:M.

4. **Alias são imutáveis após criação.** Uma vez que uma variação de grafia é
   registrada em `author_aliases`, ela nunca é removida — apenas o
   `canonical_author` apontado pode mudar via curadoria.

5. **`validation_need` é acumulativo.** Cada vez que um conflito é detectado,
   o campo é marcado como `1`. Só volta a `0` quando o conflito é resolvido
   via curadoria (ação `keep_current` ou resolução do último conflito pendente).

6. **Retrocompatibilidade.** O campo `publication_id` em `CitedReference` é
   mantido como legacy (nullable). Dados migrados mantêm o FK original para
   não quebrar queries existentes.

7. **Normalização de título é tolerante.** Lowercase, remoção de pontuação
   e colapsamento de espaços permitem matching mesmo com variações menores
   de formatação.

---

## Script de Migração

O script `backend/scripts/migrate_cited_references.py` executa a migração
de dados existentes:

```bash
python -m backend.scripts.migrate_cited_references
```

**O que faz:**
1. Cria a tabela `publication_cited_references` se não existir
2. Para cada `CitedReference` com `publication_id` não-nulo, insere vínculo
   na tabela associativa
3. Deduplica referências com mesmo `canonical_author_id` + título normalizado + ano
4. Mantém a referência mais antiga (menor `id`), revincula todas as publicações,
   remove as duplicatas

**Pré-requisitos:**
- Tabelas `publications`, `cited_references`, `canonical_authors` devem existir
- Banco SQLite no caminho `academic_data.db` (raiz do projeto)
