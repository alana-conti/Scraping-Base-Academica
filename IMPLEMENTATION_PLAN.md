# Plano de Implementação: Refatoração do Pipeline de Citações

## Visão Geral

**Objetivo:** Remover a segmentação local de referências (regex) e migrar para um fluxo onde a LLM faz segmentação + estruturação numa única passada na Fase 2.

**Fluxo Atual:**
```
Phase 1 Dispatch → LLM identifica faixa de páginas
Phase 1 Collect → Extrai texto do PDF → segment_references_into_blocks (regex) → salva N × CitedReference(status="pending_parsing")
Phase 2 Dispatch → Query CitedReference(status="pending_parsing") → chunks de 30 → LLM estrutura
Phase 2 Collect → Atualiza CitedReference existentes por offset → resolve autor canônico
```

**Novo Fluxo:**
```
Phase 1 Dispatch → LLM identifica faixa de páginas (INALTERADO)
Phase 1 Collect → Extrai texto do PDF → salva page_range em arquivo temp → atualiza Publication.status = REFERENCES_PARSING
Phase 2 Dispatch → Query Publication(status="REFERENCES_PARSING") → lê PDF nos ranges → 1 batch item/pub → LLM segmenta + estrutura
Phase 2 Collect → Cria CitedReference individuais já estruturados → resolve autor canônico
```

---

## Alterações por Arquivo

### 1. `backend/database/models.py`

#### Publication (L42-69) — Adicionar coluna `status`

Inserir após a linha 64 (`scraped_at`):

```python
status = Column(String, nullable=False, default='REFERENCES_IDENTIFICATION')
# Valores: REFERENCES_IDENTIFICATION | REFERENCES_PARSING | REFERENCES_COMPLETED
```

**Nota:** Não existe coluna `status` na tabela `Publication`. A única `status` no models.py é na `ReferenceExtractionLog` (L249). Sem conflito.

#### CitedReference (L205-221) — NENHUMA MUDANÇA

Manter `validation_status` e todas as outras colunas. Valores relevantes no novo fluxo:
- `pending` — autor ambíguo, precisa de curadoria manual
- `approved` — referência estruturada e autor resolvido
- Valores removidos: `pending_parsing`, `processing_batch`, `edited`

#### ReferenceExtractionLog (L244-253) — NENHUMA MUDANÇA

Continua sendo usada para:
- Filtrar pubs já processadas no Phase 1 dispatch (L781-785)
- Registrar falhas (`FAILED_OCR_EMPTY`, `FAILED_PARSING`, etc.)

---

### 2. `backend/utils/citation_parser.py`

#### 2.1 REMOVER: `segment_references_into_blocks` (L175-241)

Deletar toda a função. Substituída pela LLM na Fase 2.

#### 2.2 MODIFICAR: `collect_page_detection_pipeline` (L922-1087)

**O que muda:** Em vez de chamar `segment_references_into_blocks` e inserir N registros `CitedReference`, salva o range de páginas em arquivo temporário e atualiza `Publication.status`.

**Estrutura do arquivo temporário** (`page_ranges_{timestamp}.json`):
```json
{
  "123": {"pagina_inicio": 45, "pagina_fim": 52},
  "456": {"pagina_inicio": 78, "pagina_fim": 81}
}
```

**Novo fluxo da função (passo a passo):**

1. Ler `batch_id` de `last_batch_pagedetect_id.txt` (INALTERADO — L929-937)
2. Consultar status do job OpenAI (INALTERADO — L943-952)
3. Baixar resultados JSONL (INALTERADO — L956)
4. Para cada resultado do JSONL (loop L961):
   - Parsear `custom_id` e extrair `pub_id` (INALTERADO — L965-969)
   - Parsear `pagina_inicio`, `pagina_fim` da resposta da LLM (INALTERADO — L972-993)
   - **NOVO:** Adicionar `{pub_id: {"pagina_inicio": start_p, "pagina_fim": end_p}}` num dict `ranges_dict`
   - **NOVO:** Buscar `Publication` e atualizar `pub.status = "REFERENCES_PARSING"`
   - **REMOVER:** Abertura do PDF com pdfplumber (L1012-1025)
   - **REMOVER:** Chamada a `segment_references_into_blocks` (L1037)
   - **REMOVER:** Inserção de `CitedReference` (L1048-1060)
   - Manter `ReferenceExtractionLog` com `status="SUCCESS"` (L1063-1066)
   - Incrementar `success_count`
5. `db.commit()` (INALTERADO — L1077)
6. **NOVO:** Salvar `ranges_dict` em arquivo `page_ranges_{timestamp}.json`
7. **NOVO:** Salvar nome do arquivo em `last_page_ranges_file.txt`
8. Retornar mensagem de sucesso atualizada

#### 2.3 MODIFICAR: `collect_vision_fallback_pipeline` (L446-565)

**Caminho paralelo:** O Vision Fallback continua criando `CitedReference` diretamente (pois a LLM vision já retorna citações segmentadas), MAS agora com `validation_status="approved"` em vez de `"pending_parsing"`.

**Mudanças:**
- L543: `validation_status="pending_parsing"` → `validation_status="approved"`
- **NÃO** atualiza `Publication.status` (resolução autônoma)
- **NÃO** salva page_ranges (não precisa de Phase 2)

#### 2.4 MODIFICAR: `start_citation_parsing_pipeline` (L1093-1200)

**O que muda:** Em vez de query `CitedReference(status='pending_parsing')`, query `Publication(status='REFERENCES_PARSING')`.

**Novo fluxo:**

1. **NOVO:** Ler `last_page_ranges_file.txt` para obter o arquivo de ranges
2. **NOVO:** Ler o arquivo JSON de ranges → `ranges_dict`
3. **NOVO:** Query `Publication WHERE status = 'REFERENCES_PARSING' AND caminho_local IS NOT NULL AND caminho_local != ''` com `LIMIT(limit_citations)`
4. **NOVO:** Para cada publicação:
   - Buscar `pagina_inicio`, `pagina_fim` de `ranges_dict[str(pub.id)]`
   - Abrir PDF com pdfplumber, extrair texto das páginas identificadas
   - Montar `data_list.append({"publication_id": pub.id, "raw_references_text": full_text})`
5. **REMOVER:** Lógica de agrupamento por pub + chunks de 30 + absorção de `__` (L1114-1154)
6. **REMOVER:** Marcação de `CitedReference` como `processing_batch` (L1180-1183)
7. Chamar `create_citation_parser_batch_file(data_list)` (modificado — ver 2.6)
8. Upload + criar batch job (INALTERADO — L1165-1178)
9. Salvar batch_id em `last_batch_citparse_id.txt` (INALTERADO)
10. Retornar mensagem de sucesso

#### 2.5 MODIFICAR: `build_citation_extraction_prompt` (L139-172)

**Novo prompt:** Pedir à LLM que **segmente** o bloco de texto em referências individuais **e** estruture cada uma.

**Mudanças:**
- Input: texto bruto cru (string), não lista numerada
- Output: array JSON com campos estruturados **+ `raw_text`** (texto bruto da referência segmentada)
- Adicionar instrução de segmentação no prompt
- Manter regra de `__` (continuação de autor)

**Novo formato de retorno esperado:**
```json
[
  {
    "raw_text": "SILVA, J. Título da obra. Local: Editora, 2020.",
    "author": "SILVA, J.",
    "title": "Título da obra",
    "year": 2020,
    "type": "Livro",
    "university": null
  }
]
```

#### 2.6 MODIFICAR: `create_citation_parser_batch_file` (L601-633)

**Novo formato de input:**
```python
data_list = [
    {"publication_id": 123, "raw_references_text": "SILVA, J. Título...\nSOUZA, A. Outro título..."},
    {"publication_id": 456, "raw_references_text": "..."}
]
```

**Mudanças:**
- `custom_id`: `citparse_{pub_id}` (sem `start_offset`)
- Chamar `build_citation_extraction_prompt` com string de texto cru (não lista)
- Body do request: manter `response_format: json_object`, `temperature: 0.0`

#### 2.7 MODIFICAR: `collect_citation_parsing_pipeline` (L1203-1326)

**O que muda:** Em vez de atualizar `CitedReference` existentes por offset, **cria** registros novos.

**Novo fluxo:**

1. Ler batch_id de `last_batch_citparse_id.txt` (INALTERADO — L1210-1217)
2. Consultar status do job (INALTERADO — L1219-1227)
3. Baixar resultados JSONL (INALTERADO — L1231)
4. Para cada resultado do JSONL (loop L1233):
   - Parsear `custom_id` → extrair `pub_id` (formato: `citparse_{pub_id}`, sem `start_offset`)
   - Parsear array JSON retornado pela LLM (segmentação + estruturação)
   - Para cada item do array:
     - Criar `CitedReference(publication_id=pub_id, raw_text=item["raw_text"], parsed_title=item["title"], ...)`
     - Chamar `resolve_author_entity(db, item["author"])` → obter `author_id, is_ambiguous`
     - Se ambíguo: `validation_status = "pending"`
     - Se resolvido: `validation_status = "approved"`
   - **NOVO:** Atualizar `Publication.status = "REFERENCES_COMPLETED"` para esta pub
5. **REMOVER:** Busca de `CitedReference(status='processing_batch')` (L1275-1278)
6. **REMOVER:** Reset de `validation_status` para `pending_parsing` (L1312-1317)
7. Commit
8. Retornar mensagem de sucesso

---

### 3. `backend/main.py`

#### 3.1 MODIFICAR: Rota `/api/citations/extract-parsing` (L1391-1396)

Parâmetro `limit` agora filtra publicações (não citações). Sem mudança na assinatura — o `limit` já é passado como query param.

#### 3.2 NENHUMA MUDANÇA: Rotas `/api/citations/extract-pagedetect` e `/api/citations/collect-citation-detection`

Assinaturas e comportamento mantidos.

#### 3.3 NENHUMA MUDANÇA: Rota `/api/citations/resolve-conflict` (L1460-1512)

Lógica de resolução de conflitos mantida com `validation_status`.

#### 3.4 NENHUMA MUDANÇA: Rota `/api/citations/pending-conflicts` (L1407-1457)

Continua filtrando por `CitedReference.validation_status == 'pending'`.

#### 3.5 NENHUMA MUDANÇA: Rota `/api/citations/list` (L1515-1563)

Continua retornando `validation_status` no response.

---

### 4. Frontend — NENHUMA MUDANÇA NECESSÁRIA

- `frontend/src/services/api.js` — Assinaturas das funções mantidas
- `frontend/src/pages/AdminControl.jsx` — Fluxo de botões mantido
- `frontend/src/components/CitationsAnalysis.jsx` — Renderização mantida

---

## Arquivos Temporários (Novos)

| Arquivo | Criado por | Lido por | Conteúdo |
|---------|-----------|----------|----------|
| `page_ranges_{timestamp}.json` | Phase 1 Collect | Phase 2 Dispatch | `{"pub_id": {"pagina_inicio": int, "pagina_fim": int}}` |
| `last_page_ranges_file.txt` | Phase 1 Collect | Phase 2 Dispatch | Nome do último arquivo de ranges |
| `last_batch_citparse_id.txt` | Phase 2 Dispatch | Phase 2 Collect | ID do batch job (JÁ EXISTE) |

---

## Itens para Removidos (Resumo)

| # | Item | Arquivo | Linhas | Razão |
|---|------|---------|--------|-------|
| 1 | `segment_references_into_blocks` | `citation_parser.py` | 175-241 | Substituído por LLM |
| 2 | Lógica de chunks de 30 + absorção `__` | `citation_parser.py` | 1114-1154 | Cada pub é 1 batch item |
| 3 | Query `CitedReference(status='pending_parsing')` | `citation_parser.py` | 1100-1105 | Substituído por `Publication.status` |
| 4 | Marcação `processing_batch` | `citation_parser.py` | 1180-1183 | Sem status intermediário |
| 5 | Rollback para `pending_parsing` | `citation_parser.py` | 1194-1195 | Sem status intermediário |
| 6 | Query `processing_batch` no collect | `citation_parser.py` | 1275-1278 | Cria registros novos |
| 7 | Reset para `pending_parsing` no collect | `citation_parser.py` | 1312-1317 | Sem status intermediário |
| 8 | Inserção `CitedReference` no Phase 1 Collect | `citation_parser.py` | 1048-1060 | Phase 1 só salva ranges |
| 9 | Abertura PDF com pdfplumber no Phase 1 Collect | `citation_parser.py` | 1012-1025 | Phase 2 lê o PDF |
| 10 | `validation_status="pending_parsing"` no Vision Fallback | `citation_parser.py` | 543 | Vision usa `approved` direto |

---

## Ordem de Implementação Recomendada

1. **`models.py`** — Adicionar coluna `status` na `Publication`
2. **`citation_parser.py`** — Remover `segment_references_into_blocks`
3. **`citation_parser.py`** — Modificar `collect_page_detection_pipeline` (salvar ranges + atualizar status)
4. **`citation_parser.py`** — Modificar `collect_vision_fallback_pipeline` (mudar `pending_parsing` → `approved`)
5. **`citation_parser.py`** — Modificar `build_citation_extraction_prompt` (novo prompt com segmentação)
6. **`citation_parser.py`** — Modificar `create_citation_parser_batch_file` (novo formato de input)
7. **`citation_parser.py`** — Modificar `start_citation_parsing_pipeline` (query pubs + ler ranges + extrair texto)
8. **`citation_parser.py`** — Modificar `collect_citation_parsing_pipeline` (criar registros + atualizar pub status)
9. **`main.py`** — Ajustes pontuais se necessário

---

## Observações Importantes

### Vision Fallback como Caminho Paralelo

O Vision Fallback permanece como um caminho autônomo que cria `CitedReference` diretamente. Ele NÃO:
- Atualiza `Publication.status`
- Salva page_ranges
- Passa pela Fase 2

Isso porque o Vision Fallback é para PDFs escaneados onde a extração de texto via pdfplumber não funciona. A LLM vision já faz a segmentação + estruturação numa única passada.

### `CitedReference.raw_text` no Novo Fluxo

O campo `raw_text` continua existindo. Agora armazena o texto da citação tal como segmentado pela LLM (não o bloco cru). O prompt da Fase 2 pede à LLM que retorne também o `raw_text` de cada referência segmentada.

### `ReferenceExtractionLog` Continua Necessária

A tabela continua sendo usada para:
- Filtrar pubs já processadas no Phase 1 dispatch
- Registrar falhas de extração

### Migração do Banco de Dados

Adicionar a coluna `status` na tabela `publications`:
```sql
ALTER TABLE publications ADD COLUMN status VARCHAR NOT NULL DEFAULT 'REFERENCES_IDENTIFICATION';
```

Publicações existentes receberão `REFERENCES_IDENTIFICATION` automaticamente.
