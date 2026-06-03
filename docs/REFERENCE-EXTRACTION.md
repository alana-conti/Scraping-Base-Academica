# Pipeline de Extração de Referências

Arquivo principal: `backend/utils/citation_parser.py`

## Visão Geral

O pipeline de extração de referências bibliográficas é dividido em duas fases que operam em cascata:

```
PDF → [Fase 1] Detecção de páginas de referências → [Fase 2] Estruturação das citações
         (gpt-5.4-nano)                                 (gpt-5.4-mini)
```

Cada fase tem um par de funções: `start_*` (envia o lote para a OpenAI) e `collect_*` (coleta e processa os resultados).

---

## Fase 1 — Detecção de páginas de referências

**Funções:** `start_page_detection_pipeline` / `collect_page_detection_pipeline`

**Modelo:** `gpt-5.4-nano` (linha 12)

### Fluxo

1. **Seleção:** Busca publicações com PDF local válido que ainda não tenham log de extração (`ReferenceExtractionLog`).

2. **Extração do tail do PDF (`extract_pdf_tail`):**
   - Abre o PDF com `pdfplumber`
   - Calcula quantas páginas finais analisar: `max(30, ceil(total_pages * 0.30))`
   - Extrai o texto das últimas N páginas
   - Limpa caracteres de controle com regex (preservando acentos)

3. **Detecção heurística do cabeçalho (`find_references_start_page` + `REFERENCES_HEADER_PATTERNS`):**
   - Varre as páginas de trás pra frente
   - Busca por padrões como `REFERÊNCIAS`, `REFERENCES`, `BIBLIOGRAFIA`, etc.
   - Suporta prefixos numéricos: `1. REFERÊNCIAS`, `1) REFERÊNCIAS`, `6 REFERÊNCIAS`, `1.2.3 REFERÊNCIAS`
   - Se encontrou: retorna apenas as páginas a partir do cabeçalho
   - Se não encontrou: fallback para as últimas 20 páginas

4. **Envio para IA:**
   - Constrói prompt com as páginas extraídas
   - Envia batch para OpenAI via `client.batches.create`
   - Janela de 24h para conclusão

5. **Coleta dos resultados:**
   - IA retorna JSON com `pagina_inicio`, `pagina_fim` e `is_valid`
   - Se válido: reabre o PDF, lê a faixa exata de páginas
   - Chama `segment_references_into_blocks()` para quebrar o texto em citações individuais
   - Salva cada citação como `CitedReference` (status `pending_parsing`)

### Verificação de densidade textual

Antes de enviar à IA, o sistema verifica se a densidade textual extraída é suficiente. Se a média de caracteres por página for inferior a **150 chars/página**, a publicação é marcada como `FAILED_OCR_EMPTY` — indicando provável PDF escaneado sem camada de texto ou com OCR extremamente fragmentado. Isso evita falsos positivos onde a IA recebe texto ruidoso demais para processar.

### Taxa de acerto da detecção heurística

Testado com 30 PDFs reais:

| Status | Quantidade | % |
|---|---|---|
| Identificados corretamente | 29 | 96,7% |
| Não identificados (PDF escaneado sem OCR) | 1 | 3,3% |

### Estratégia de fallback

Se a heurística não encontrar o cabeçalho de referências, o sistema retorna as últimas 20 páginas do PDF. Isso garante que mesmo em casos onde o cabeçalho tem um formato não previsto, a IA ainda recebe conteúdo para analisar.

---

## Fase 2 — Estruturação das citações

**Funções:** `start_citation_parsing_pipeline` / `collect_citation_parsing_pipeline`

**Modelo:** `gpt-5.4-mini` (linha 13)

### Fluxo

1. **Seleção:** Busca `CitedReference` com status `pending_parsing`

2. **Agrupamento:** Organiza as citações em blocos de até 10 por publicação

3. **Envio para IA:**
   - Constrói prompt pedindo estruturação em JSON
   - Campos extraídos: `author`, `title`, `year`, `type`, `university`
   - Envia batch para OpenAI

4. **Coleta dos resultados:**
   - Extrai o array JSON da resposta
   - Mapeia cada item para o `CitedReference` correspondente
   - Atualiza os campos estruturados no banco
   - Chama `resolve_author_entity()` para associar/desambiguar autores
   - Marca como `approved` ou `pending` (se ambiguidade detectada)

### Resolução de autores (`resolve_author_entity`)

A função busca por:
1. Correspondência exata de nome canônico
2. Correspondência em aliases existentes
3. Desambiguação por sobrenome + inicial do prenome
4. Criação de novo autor canônico (caso não encontre)

---

## Pontos de Atenção

| # | Descrição | Status | Severidade |
|---|---|---|---|
| 1 | **Limpeza de controle chars ausente na reabertura do PDF** — Em `collect_page_detection_pipeline`, o texto extraído na reabertura do PDF agora passa pelo mesmo `re.sub` de limpeza aplicado em `extract_pdf_tail`. | **Resolvido** | — |
| 2 | **PDFs escaneados sem camada de texto** — O sistema agora verifica a densidade textual (mínimo 150 chars/página) antes de enviar à IA. PDFs abaixo do limiar são marcados `FAILED_OCR_EMPTY`. PDFs parcialmente digitalizados com texto fragmentado mas acima do limiar ainda podem gerar resultados de baixa qualidade. Integração de OCR externo (Tesseract, AWS Textract, Azure Document Intelligence) continua necessária para resolver completamente. | **Mitigado** | Média |
| 3 | **Fallback das últimas 20 páginas pode ser insuficiente** — Se a heurística não achar o cabeçalho e o PDF tiver mais de 20 páginas de anexos após as referências, o fallback pode entregar só anexos para a IA, gerando falso positivo. | Aberto | Baixa |
| 4 | **Dependência sequencial das fases** — A Fase 2 depende integralmente do sucesso da Fase 1. Se a Fase 1 falha (status `FAILED_*`), aquele PDF nunca é processado pela Fase 2. Não há mecanismo de retry ou reprocessamento automático. Publicações com falha ficam excluídas permanentemente do pipeline (decisão de design confirmada — futuramente será alterada a query para permitir reprocessamento com OCR). | Aberto (design intencional) | Média |

---

## Fluxo de Dados entre as Fases

```
                            Fase 1                                   Fase 2
                    ┌──────────────────┐                    ┌──────────────────┐
  PDF ────────────▶ │ extract_pdf_tail │                    │  CitedReference  │
                    └────────┬─────────┘                    │ pending_parsing  │
                             │                              └────────┬─────────┘
                             ▼                                       ▼
                    ┌──────────────────┐                    ┌──────────────────┐
                    │   IA valida a    │                    │   IA estrutura   │
                    │ faixa de páginas │                    │  cada citação    │
                    └────────┬─────────┘                    └────────┬─────────┘
                             │                                       │
                             ▼                                       ▼
                    ┌──────────────────┐                    ┌──────────────────┐
                    │  segment_into_   │                    │  resolve_author  │
                    │  blocks()        │                    │  _entity()       │
                    └────────┬─────────┘                    └────────┬─────────┘
                             │                                       │
                             ▼                                       ▼
                    ┌──────────────────┐                    ┌──────────────────┐
                    │  CitedReference  │                    │  approved/pending│
                    │  pending_parsing │                    │                  │
                    └──────────────────┘                    └──────────────────┘
```

## Modelos de Dados Envolvidos

- `Publication` — Tese/dissertação com referência ao PDF local
- `CitedReference` — Citação bruta extraída (+ campos estruturados após Fase 2)
- `ReferenceExtractionLog` — Log de status da Fase 1 por publicação
- `CanonicalAuthor` — Autor canônico (entidade única)
- `AuthorAlias` — Variações de nome de um mesmo autor
