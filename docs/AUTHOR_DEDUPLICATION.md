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
                                                          └──────────────────┘
                    ┌──────────────────────────┐
                    │ cited_reference_authors   │
                    │ (N:M com estado)          │
                    ├──────────────────────────┤
                    │ cited_reference_id (FK)   │
                    │ canonical_author_id (FK)  │
                    │ ordem                     │
                    │ validation_need           │  0=aprovado, 1=pendente
                    └─────────────┬────────────┘
                                  │
                     ┌─────────────▼────────────┐
                     │     CanonicalAuthor       │
                     ├──────────────────────────┤
                     │ id                        │
                     │ canonical_name             │
                     │ openalex_author_id        │ NULL, UNIQUE, índice — vínculo externo auditável
                     └─────────────┬────────────┘
                                   │
                     ┌─────────────▼────────────┐
                     │       AuthorAlias         │
                     ├──────────────────────────┤
                     │ canonical_author_id (FK)  │
                     │ alias_name                │ UNIQUE por autor
                     └──────────────────────────┘

                     ┌──────────────────────────┐
                     │ openalex_work_cache       │ TTL 30d — obra por titulo+ano
                     ├──────────────────────────┤
                     │ cited_reference_id (FK)   │
                     │ query_title / query_year  │
                     │ openalex_id / confidence  │
                     │ authorships_json          │
                     └──────────────────────────┘

                     ┌──────────────────────────┐
                     │ openalex_author_cache     │ TTL 30d — lista de obras por autor
                     ├──────────────────────────┤
                     │ openalex_author_id (UQ)   │
                     │ works_json / works_count  │
                     └──────────────────────────┘
```

### Tabelas principais

| Tabela | Papel |
|--------|-------|
| `canonical_authors` | Entidade canônica de autor (nome completo normalizado) + `openalex_author_id` (TEXT UNIQUE NULL, índice) — vínculo externo preenchido só após curadoria HIGH |
| `author_aliases` | Variações de grafia registradas pela curadoria quando a automação futura é solicitada |
| `cited_references` | Referência bibliográfica extraída de uma publicação |
| `cited_reference_authors` | Tabela associativa N:M entre referências e autores canônicos (com `validation_need`) |
| `publication_cited_references` | Tabela associativa N:M (qual publicação cita qual referência) |
| `openalex_work_cache` | Cache por obra: `query_title`+`query_year` → `Work` + `confidence` (`HIGH` exige `normalize_title` exato + `year` exato). TTL 30d (`OPENALEX_TTL_DAYS`). |
| `openalex_author_cache` | Cache por autor: `openalex_author_id` → lista de `works` (`display_name`, `publication_year`, `authorships`). Reaproveitado na expansão 2.1 para múltiplas refs do mesmo autor sem nova chamada. TTL 30d. |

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
│           ├──▶ Alias em author_aliases? (todos formatos)     │
│           │        → 1 alvo: Retorna ID                      │
│           │        → >1 alvo: PENDENTE (nunca .first())      │
│           ├──▶ Match exato em canonical_authors? → Retorna ID│
│           ├──▶ Abreviação sem alias          → PENDENTE      │
│           ├──▶ Nome completo, 1 candidato    → Retorna ID    │
│           ├──▶ Iniciais + sobrenome (N candidatos)→ CONFLITO │
│           └──▶ Nenhum match                     → Cria novo   │
│                                                             │
│  find_similar_cited_reference()                              │
│           │                                                  │
│           ├──▶ Título normalizado + ano (ambos informados)?  │
│           │         → REAPROVEITA referência existente       │
│           └──▶ Sem match → Cria CitedReference nova          │
└─────────────────────────────────────────────────────────────┘
```

Durante a coleta da Fase 2, autores novos recebem `flush` para obter o ID,
mas não recebem `commit` próprio. Eles só são persistidos junto com as
referências e os vínculos quando toda a coleta do job é confirmada.

### 3. Contadores retornados

- **`success_count`** — referências novas criadas
- **`reused_count`** — referências reaproveitadas (dedup)
- **`ambiguity_count`** — ambiguidades de autor detectadas

---

## Resolução de Autor

A função `resolve_author_entity` (citation_parser.py) implementa a
árvore de decisão de desambiguação:

### Passo 1 — Match por alias

Busca `author_aliases` onde `alias_name` é igual ao nome limpo (UPPER).
A busca cobre **todos** os formatos de nome, inclusive abreviados
(ex: `CONTI, A.`). O alias vence o match exato: é uma decisão explícita da
curadoria, enquanto um canônico com o mesmo nome pode ser um provisório órfão.

- **Exatamente um alvo**: retorna `canonical_author_id` com `validation_need=False`.
- **Múltiplos alvos** (mesmo alias em autores distintos, dados legados):
  nunca escolhe um deles silenciosamente; retorna pendência segura.
- Alias são criados apenas pela curadoria manual (ver ação Mesclar com
  automação); é a única exceção à regra de abreviação pendente (Passo 3).

### Passo 2 — Match exato

Busca `canonical_authors` onde `canonical_name` é igual ao nome limpo (UPPER).
Se encontra, retorna o ID sem flag de ambiguidade.

### Passo 3 — Detecção de ambiguidade (iniciais)

Se o nome segue o padrão `SOBRENOME, I.` ou `SOBRENOME, I. I.`:

1. Busca todos os `canonical_authors` cujo nome começa com `SOBRENOME,`
2. Filtra por aqueles cuja primeira letra do prenome bate com a inicial
3. Se **nome completo e 1 candidato**: retorna o ID diretamente (sem criar alias)
4. Se **nome abreviado e 1 candidato**: retorna o ID com `validation_need = 1` —
   abreviação sem alias é **sempre pendente**, mesmo com um único candidato
   (um homônimo pode ainda não estar na base)
5. Se **N candidatos**: marca `validation_need = 1` e retorna com flag `is_ambiguous = True`

### Passo 4 — Criação de novo autor

Se nenhum passo anterior produziu match:
1. Cria novo `CanonicalAuthor` com o nome normalizado para UPPER
2. Retorna o novo ID

> **Nota:** Alias são criados apenas pela curadoria manual no frontend, quando
> a ação **Mesclar** é confirmada com a opção de resolução automática marcada;
> nunca pelo pipeline automático.

### Exemplo prático

| Input | Resultado |
|-------|-----------|
| `CONTI, A.` | Com alias único criado pela curadoria → ID canônico, sem conflito |
| `CONTI, ALANA` | Sem alias, match exato → ID canônico, sem conflito |
| `CONTI, A.` | Sem alias, 1 candidato (CONTI, ALANA) → **Pendente** (abreviado) |
| `CONTI, A.` | Sem alias, 2+ candidatos (CONTI, ALANA + CONTI, AMANDA) → **Conflito** |
| `SILVA, João Pedro` | Sem match → Cria novo canonical_author (`SILVA, JOÃO PEDRO`) |

---

## Deduplicação de Referências

Antes de criar uma nova `CitedReference`, o sistema verifica se já existe
uma referência equivalente via `find_similar_cited_reference`.

### Critérios de matching

| Critério | Obrigatório | Como compara |
|----------|-------------|--------------|
| `parsed_title` | Sim | Normalizado: lowercase, sem pontuação, espaços colapsados |
| `parsed_year` | Sim | Igualdade exata |

Título **e** ano devem ser não-nulos e combinarem para considerar match. Autores **não** são verificados — se título + ano coincidem, a referência é reaproveitada automaticamente.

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

- **Match encontrado (título + ano)**: cria apenas vínculo na tabela `publication_cited_references` (a referência já existe no banco)
- **Sem match**: cria `CitedReference` nova + vínculo N:M + cria vínculo legacy em `publication_id`

> **Nota:** Autores não influenciam na deduplicação. Se duas referências têm título e ano iguais,
> mas autores diferentes (ou um sem autor), elas são tratadas como a mesma referência.

### Tabela associativa N:M

A tabela `publication_cited_references` permite que múltiplas publicações
compartilhem a mesma referência. O campo `publication_id` em `CitedReference`
é mantido como legacy (nullable) para retrocompatibilidade.

---

## Curadoria Manual (Frontend)

A página `AdminControl.jsx` exibe um card "Curadoria de Conflitos e
Iniciais Parecidas" que lista todas as `CitedReference` com
pelo menos um autor com `validation_need = 1`.

### Como funciona a UI

Cada referência aparece **uma vez**, com seus autores conflitantes aninhados.
Para cada autor conflitante, o curador pode escolher uma das 3 ações.

### Ações disponíveis

| Ação | Descrição | Efeito |
|------|-----------|--------|
| **Mesclar** | Associa o autor da referência a um autor canônico existente | Troca `canonical_author_id` somente no vínculo atual e zera `validation_need`; remove o autor provisório se ele ficar sem vínculos (órfão) |
| **Criar Novo** | Cria um novo autor canônico com nome completo | Troca `canonical_author_id` na join table, zera `validation_need`; remove o autor provisório se ele ficar sem vínculos (órfão) |
| **Aprovar** | Mantém o autor canônico atual como correto | Zera `validation_need` na join table; nunca remove o autor |

### Opções explícitas de automação e lote

| Opção | Ações disponíveis | Efeito |
|---|---|---|
| **Resolver automaticamente para este autor no futuro** | Mesclar | Cria um alias e também resolve os vínculos pendentes ligados ao mesmo autor provisório. Sem a opção, Mesclar afeta somente a referência atual. |
| **Aplicar a todos os vínculos pendentes deste autor provisório** | Criar Novo, Aprovar | A interface mostra a quantidade de vínculos afetados e pede confirmação. O lote é limitado ao mesmo `canonical_author_id` provisório. |

No lote de **Criar Novo**, um único novo autor canônico é criado e todos os
vínculos pendentes do autor provisório são transferidos para ele com
`validation_need = 0`; a ordem de autoria é preservada. Nenhum alias é criado.

No lote de **Aprovar**, os autores vinculados não são alterados: apenas todos
os vínculos pendentes do mesmo autor provisório recebem
`validation_need = 0`. Nenhum autor ou alias é criado.

Se o nome informado em **Criar Novo** for igual ao nome já exibido para o
autor, a interface trata a ação como **Aprovar**.

### Fluxo na UI

1. Card carrega conflitos via `GET /api/citations/pending-conflicts`
2. Para cada referência, exibe: texto bruto, título mapeado, ano/tipo, universidade
3. Lista os autores conflitantes, cada um com seus candidatos e botões de ação
4. Usuário resolve cada autor individualmente. Ao marcar “Resolver
   automaticamente para este autor no futuro” junto de **Mesclar**, o sistema
   cria um alias e resolve os vínculos pendentes associados ao mesmo autor
   temporário. Em **Criar Novo** ou **Aprovar**, pode marcar “Aplicar a todos
   os vínculos pendentes deste autor provisório”; a interface mostra a
   quantidade afetada e pede confirmação.
5. Requisição `POST /api/citations/resolve-conflict` com `reference_id`, `author_id`, `action`,
   `candidate_author_id` ou `new_author_name`. A automação é controlada por
   `auto_resolve_alias`.

---

## Endpoints da API

### `GET /api/citations/pending-conflicts`

Retorna todas as referências com pelo menos um autor pendente de validação.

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
    "publication_title": "Análise de Dados...",
    "authors": [
      {
        "author_id": 8,
        "author_name": "CONTI, A.",
        "candidates": [
          {"candidate_id": 9, "candidate_name": "CONTI, ALANA"},
          {"candidate_id": 10, "candidate_name": "CONTI, AMANDA"}
        ]
      }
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
  "author_id": 8,
  "action": "associate",
  "candidate_author_id": 9,
  "new_author_name": null,
  "auto_resolve_alias": false,
  "apply_to_all_pending": false
}
```

**Ações:**
- `associate` — exige `candidate_author_id`. Atualiza `canonical_author_id` no vínculo atual e zera `validation_need`. Somente com `auto_resolve_alias=true` cria alias e resolve os demais vínculos pendentes do mesmo autor temporário.
- `create_new` — exige `new_author_name`. Atualiza `canonical_author_id` no vínculo atual e zera `validation_need`. Com `apply_to_all_pending=true`, cria um único novo autor e transfere para ele todos os vínculos pendentes do mesmo autor provisório, sem criar alias.
- `keep_current` — não exige campos extras. Zera `validation_need` no vínculo atual. Com `apply_to_all_pending=true`, aprova todos os vínculos pendentes do mesmo autor provisório, sem alterar o autor nem criar alias.

### `GET /api/citations/authors`

Lista todos os autores canônicos com paginação e busca (aba Autores do Painel de Controle).

**Query params:** `search` (opcional, substring de `canonical_name`), `skip`, `limit`.

**Response:** `{ items: [{ id, canonical_name, openalex_author_id, n_references, n_pending, aliases: [{ id, alias_name }] }], total, skip, limit }`

### `POST /api/citations/authors/merge`

Unifica dois autores canônicos (`merge_id` absorvido por `keep_id`).

**Body:**
```json
{
  "keep_id": 9,
  "merge_id": 8,
  "create_alias": true
}
```

**Efeitos:**
- Transfere todos os vínculos `cited_reference_authors` (preserva `ordem`; em duplicata na mesma referência mantém aprovado se qualquer lado estava aprovado).
- Absorve os aliases do autor mergeado (respeita a unicidade global de `alias_name`).
- Com `create_alias=true`, o nome da variante absorvida vira alias do mantido (falha 409 se o alias já pertencer a outro autor).
- Herda `openalex_author_id` se o mantido não tiver; falha 409 se ambos tiverem ids distintos.
- Remove o autor absorvido e invalida o cache da rede de citações.
- `moved_links` conta todo vínculo absorvido: inserido como novo ou
  consolidado (deduplicado) no vínculo já existente, sem perda de aprovação.

### `GET /api/citations/authors/merge-preview`

Preview somente-leitura de uma unificação em lote (aba Autores → modal
"Revisar e unificar"). Não escreve nada.

**Query params:** `keep_id` (autor principal, destino), `merge_ids`
(IDs a absorver, separados por vírgula; o próprio `keep_id` é ignorado).

**Response:** `{ keep: { id, canonical_name }, items: [...], totals }`.
Cada item:
`{ id, canonical_name, n_links, n_publications, n_aliases, n_overlap,
alias_status, openalex_conflict }`, onde:
- `n_links` — vínculos a transferir;
- `n_publications` — publicações distintas afetadas (união de
  `cited_references.publication_id` + tabela N:M `publication_cited_references`);
- `n_aliases` — aliases aprovados que vêm junto;
- `n_overlap` — refs já vinculadas ao principal (serão deduplicadas);
- `alias_status` — `ok` | `taken_by_other` (409 se tentar criar) |
  `already_exists` (já é alias do principal);
- `openalex_conflict` — `true` se ambos têm `openalex_author_id` distintos
  (item bloqueado, excluído da execução).

**Fluxo em lote (frontend):** define-se 1 principal + N a absorver
(seleção sobrevive a busca/paginação) → modal mostra o preview com
checkbox "nome vira alias?" **por item** → execução sequencial de
`POST /merge` por item com status visual individual (ok com nº de
vínculos / erro com `detail`); falha num item não aborta os demais.

### `GET /api/citations/list`

Lista referências com paginação e filtros. Inclui campo `citing_publications`
com a lista de publicações que compartilham cada referência (via N:M).

**Query params:** `skip`, `limit`, `search_author`, `search_title`, `pub_type`,
`year`, `university`

---

## Regras de Negócio

1. **Um autor canônico = uma pessoa.** O objetivo é consolidar todas as grafias
   de um mesmo autor sob uma única entidade (`canonical_author`).

2. **Iniciais ambíguas → revisão humana.** A política é conservadora: qualquer
   **abreviação sem alias explícito fica pendente**, mesmo com um único
   candidato local — um homônimo pode ainda não ter sido inserido na base.
   A única exceção é um match exato em `AuthorAlias`.

3. **`raw_text` é a identidade primária da referência compartilhada.** Se duas
   publicações tiverem o mesmo texto bruto após normalização Unicode, espaços e caixa,
   uma única `CitedReference` é vinculada a ambas via tabela N:M. Essa verificação
   ocorre antes da resolução de autores, portanto uma reapresentação não cria autores
   ou conflitos de autor desnecessários. Título normalizado + ano permanecem como
   fallback para textos brutos distintos.

4. **Alias são criados apenas pela curadoria explícita.** O pipeline automático
   nunca cria alias. Um alias é adicionado somente quando o curador escolhe
   **Mesclar** e marca “Resolver automaticamente para este autor no futuro”.
   Sem essa opção, a resolução afeta apenas a referência atual. O alias vale
   para todas as grafias idênticas futuras (inclusive abreviadas) e vence o
   match exato de um provisório órfão com o mesmo nome.

5. **Alias são globalmente únicos.** A constraint `UNIQUE(alias_name)`
   (`uq_author_alias_alias_name`) impede que o mesmo nome aponte para autores
   canônicos diferentes. A migração aborta (fail-fast) se encontrar esse
   estado legado — a curadoria funde os canônicos via merge antes.

6. **`validation_need` é por autor na referência.** Cada linha em
   `cited_reference_authors` tem seu próprio `validation_need`. Quando o
   curador resolve um autor, a linha é atualizada para apontar ao autor
   canônico correto e `validation_need` vai a `0`.

7. **Retrocompatibilidade.** O campo `publication_id` em `CitedReference` é
   mantido como legacy (nullable). Dados migrados mantêm o FK original para
   não quebrar queries existentes.

8. **Normalização de título é tolerante.** Lowercase, remoção de pontuação
   e colapsamento de espaços permitem matching mesmo com variações menores
   de formatação.

9. **Lotes exigem opção explícita.** Mesclar só cria alias e resolve outras
   pendências com `auto_resolve_alias=true`. Criar Novo e Aprovar só atingem
   outras pendências com `apply_to_all_pending=true`, após confirmação na
   interface. Todos os lotes são limitados ao mesmo autor provisório.

10. **Provisórios órfãos são removidos.** Ao resolver um conflito por **Mesclar**
    ou **Criar Novo** (com ou sem lote), se o autor provisório ficar sem nenhum
    vínculo em `cited_reference_authors`, ele é removido de `canonical_authors`.
    **Aprovar** nunca remove. Sem essa remoção, uma abreviação não confirmada
    continuaria aprovando ocorrências futuras por match exato, contrariando a
    regra 2.

11. **OpenAlex é evidência, não oráculo — Etapa 2.x.** O piloto 2.0 busca `Work` por
    `title.search + publication_year` e só classifica `HIGH` quando
    `normalize_title` é exato **e** `year` é exato **e** um único `authorship` casa
    `surname+initial+ordem` com o autor pendente. A expansão 2.1 parte dessa âncora
    `HIGH`, extrai `openalex_author_id`, busca `works?filter=author.id:A…` (cache
    `openalex_author_cache`, TTL 30d) e sugere outros vínculos pendentes cujo
    `título+ano` casem `HIGH` com essa lista. O pivô continua sendo `título+ano`,
    não a string abreviada. Mesmo com `HIGH` duplo, a Etapa 2.x não executa
    lote silencioso: a UI agrupa por `openalex_author_id` e exige confirmação
    explícita (`auto_resolve_alias`) para criar alias, vincular
    `canonical_authors.openalex_author_id` e aplicar ao lote.

12. **`openalex_author_id` é vínculo auditável.** `canonical_authors.openalex_author_id`
    é `UNIQUE NULL` (múltiplos `NULL` permitidos em SQLite) com índice. Só é
    preenchido após curadoria com `HIGH` (ou na Etapa 3 com confiança auditável),
    nunca pelo pipeline sozinho na Etapa 2.0. Cache `OPENALEX_API_KEY`
    (`Authorization: Bearer`, https://help.openalex.org/api/authentication/, 10× budget, `X-RateLimit-*`)
    e `OPENALEX_TTL_DAYS=30` em `.env`.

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
