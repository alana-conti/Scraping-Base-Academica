# Estado Atual da Implementação — 26/06/2026

## Resumo

Refatoração do Pipeline de Citações concluída. Mudanças principais:
- Segmentação de referências via LLM (removida regex `segment_references_into_blocks`)
- Controle de batches via tabela `BatchJob` (sem arquivos temporários)
- Chunking por páginas (4 páginas por batch item) em vez de chunks de 30 citações
- Page ranges armazenados na tabela `Publication` (`pagina_inicio_ref`, `pagina_fim_ref`)

---

## Arquivos Modificados

### `backend/database/models.py`

**Publication** — 3 novas colunas adicionadas após `scraped_at`:
```python
status = Column(String, nullable=False, default='REFERENCES_IDENTIFICATION')
pagina_inicio_ref = Column(Integer, nullable=True)
pagina_fim_ref = Column(Integer, nullable=True)
```

**CitedReference** — default de `validation_status` alterado:
```python
# ANTES:
validation_status = Column(String, nullable=False, default="approved")

# DEPOIS:
validation_status = Column(String, nullable=False, default="pending")
```

### `backend/utils/citation_parser.py`

| Item | Estado |
|------|--------|
| `segment_references_into_blocks` | Deletada |
| `CHUNK_SIZE = 30` | Substituído por `PAGES_PER_BATCH = 4` |
| `build_citation_extraction_prompt` | Recebe string de texto cru, pede segmentação + estruturação, retorna `raw_text` |
| `create_citation_parser_batch_file` | Input: `page_start`/`page_end`. Custom_id: `citparse_{pub_id}_p{page_start}` |
| `collect_page_detection_pipeline` | Salva ranges na Publication, remove PDF read + CitedReference |
| `collect_vision_fallback_pipeline` | `pending_parsing` → `approved` |
| `start_citation_parsing_pipeline` | Query `Publication(status='REFERENCES_PARSING')`, chunking 4 páginas |
| `collect_citation_parsing_pipeline` | Cria CitedReference novos, atualiza `Publication.status` |
| `collect_citation_detection_results` | Corrigido: repassa `batch_job_id` para sub-pipelines |

---

## Novo Fluxo

```
Phase 1 Dispatch → LLM identifica faixa de páginas (INALTERADO)
Phase 1 Collect → Salva pagina_inicio_ref/pagina_fim_ref na Publication → status = REFERENCES_PARSING
Phase 2 Dispatch → Query Publication(status="REFERENCES_PARSING") → chunks de 4 páginas → LLM segmenta + estrutura
Phase 2 Collect → Cria CitedReference individuais → resolve autor → status = REFERENCES_COMPLETED
```

Vision Fallback permanece como caminho paralelo autônomo (cria CitedReference com `validation_status="approved"` direto).

---

## Migração SQL (SQLite)

Executar manualmente no banco `academic_data.db`:

```sql
-- Adicionar colunas na tabela publications
ALTER TABLE publications ADD COLUMN status VARCHAR NOT NULL DEFAULT 'REFERENCES_IDENTIFICATION';
ALTER TABLE publications ADD COLUMN pagina_inicio_ref INTEGER;
ALTER TABLE publications ADD COLUMN pagina_fim_ref INTEGER;
```

**Efeito em dados existentes:**
- `status` = `'REFERENCES_IDENTIFICATION'` (default automático)
- `pagina_inicio_ref` = `NULL`
- `pagina_fim_ref` = `NULL`

---

## Tabela BatchJob (já existente)

Não houve alteração nesta tabela. Campos relevantes:
- `id` — PK
- `openai_batch_id` — ID do batch na OpenAI
- `job_type` — `page_detection` | `citation_parsing` | `vision_fallback`
- `status` — `pending` | `in_progress` | `completed` | `failed` | `expired` | `cancelled`

Arquivos temporários removidos (todos controlados via `BatchJob`):
- `last_batch_pagedetect_id.txt`
- `last_batch_citparse_id.txt`
- `last_batch_visionfallback_id.txt`
- `page_ranges_*.json`
- `last_page_ranges_file.txt`

---

## Erros LSP Conhecidos

Os erros de tipo exibidos pelo LSP são **pré-existentes** e decorrem do uso de `Column[T]` do SQLAlchemy atribuído diretamente a variáveis Python. Não afetam execução. Exemplos:
- `Type "Column[str]" is not assignable to declared type "str | None"`
- `Cannot assign to attribute "status" for class "Publication"`

---

## Pendências

- [ ] Testar o fluxo completo end-to-end (Phase 1 Dispatch → Collect → Phase 2 Dispatch → Collect)
- [ ] Verificar comportamento do Vision Fallback com o novo default `approved`
- [ ] Atualizar `IMPLEMENTATION_PLAN.md` para refletir o estado final (pode ser descartado agora)
