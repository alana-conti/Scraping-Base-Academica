# Pipeline de Extração de Referências

Arquivo principal: `backend/utils/citation_parser.py`

## Visão Geral

O pipeline de extração de referências bibliográficas é dividido em duas fases que operam em cascata, com um fallback vision para PDFs escaneados:

```
PDF → [Fase 1] Detecção de páginas de referências → [Fase 2] Estruturação das citações
         (gpt-5.4-nano)                                 (gpt-5.4-mini)

PDF escaneado → [Fallback Vision] Detecção + extração em chamada única → [Fase 2]
                  (gpt-5.4-mini com visão)
```

Cada fase tem um par de funções: `start_*` (envia o lote para a OpenAI) e `collect_*` (coleta e processa os resultados).

---

## Fase 1 — Detecção de páginas de referências

**Funções:** `start_page_detection_pipeline` / `collect_citation_detection_results`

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
   - Se válido: grava a faixa em `Publication` e define `status = REFERENCES_PARSING`
   - Não cria `CitedReference` nesta fase; ela é criada apenas quando a Fase 2 é coletada

### Verificação de densidade textual e fallback vision

Antes de enviar à IA, o sistema verifica se a densidade textual extraída é suficiente. Se a média de caracteres por página for inferior a **150 chars/página**, a publicação é classificada como candidata ao **fallback vision** — conversão das mesmas páginas do tail para imagens (JPEG, DPI 72, escala de cinza) e envio para `gpt-5.4-mini` com capacidade de visão.

> **Status atual: SUSPENSO.** O envio de batches vision para a OpenAI está temporariamente desativado. Publicações com densidade baixa recebem apenas o log `PENDING_VISION_FALLBACK` com a mensagem "Envio OpenAI temporariamente suspenso", mas não são processadas. A função `start_vision_fallback_pipeline` não é chamada.

### Taxa de acerto da detecção heurística

Testado com 30 PDFs reais:

| Status | Quantidade | % |
|---|---|---|
| Identificados corretamente | 29 | 96,7% |
| Não identificados (PDF escaneado sem OCR) | 1 | 3,3% |

### Estratégia de fallback

Se a heurística não encontrar o cabeçalho de referências, o sistema retorna as últimas 20 páginas do PDF. Isso garante que mesmo em casos onde o cabeçalho tem um formato não previsto, a IA ainda recebe conteúdo para analisar.

---

## Fallback Vision — PDFs escaneados

**Funções:** `start_vision_fallback_pipeline` / `collect_vision_fallback_pipeline`

**Modelo:** `gpt-5.4-mini` com visão (chamada única combinada)

**Dependência:** `PyMuPDF` (fitz) para conversão PDF→imagem

### Quando é acionado

Quando a densidade textual extraída é inferior a 150 chars/página, as publicações são coletadas em `vision_candidates`. **Atualmente suspenso:** em vez de chamar `start_vision_fallback_pipeline`, o sistema apenas registra o log `PENDING_VISION_FALLBACK` e segue em frente.

### Fluxo

1. **Conversão para imagens (`pdf_pages_to_images`):**
   - Calcula o tail de páginas com a mesma fórmula do pipeline de texto: `max(30, ceil(total_pages * 0.30))`
   - Converte cada página para JPEG em escala de cinza via PyMuPDF (`dpi=72`)
   - Retorna lista de `{"page_num": int, "base64": str}`

2. **Prompt combinado (`build_vision_detection_prompt`):**
   - Envia todas as imagens com labels `--- PÁGINA X ---`
   - Instrução dupla: identificar faixa de páginas de referências E extrair citações
   - Texto extraído preservado original (sem correção de OCR)

3. **Envio para IA:**
   - Cria batch file com `image_url` content type para cada imagem
   - Envia batch para OpenAI via `client.batches.create`
   - Modelo: `gpt-5.4-mini` (mesmo modelo da Fase 2)

4. **Coleta dos resultados (`collect_vision_fallback_pipeline`):**
   - Retorna JSON com `is_valid`, `pagina_inicio`, `pagina_fim` e `citations`
   - Citações já vêm como texto bruto do LLM — **não precisa reabrir o PDF**
   - Insere cada citação como `CitedReference` (status `pending_parsing`)
   - Se falha: marca `FAILED_VISION_EMPTY`

### Endpoints

| Endpoint | Função | Descrição |
|---|---|---|
| `POST /api/citations/extract-pagedetect` | `start_page_detection_pipeline` | Dispara Fase 1. Fallback vision suspenso (apenas loga `PENDING_VISION_FALLBACK`) |
| `POST /api/citations/collect-citation-detection` | `collect_citation_detection_results` | Coleta consolidada: pipeline de texto + fallback vision |

### Status do `ReferenceExtractionLog`

| Status | Significado |
|---|---|
| `PENDING_VISION_FALLBACK` | Publicação identificada como candidata a fallback vision, mas envio suspenso (apenas logado) |
| `FAILED_VISION_EMPTY` | Fallback vision também falhou (permanente) |
| `SUCCESS` | Extração bem-sucedida (texto ou vision) |

---

## Fase 2 — Estruturação das citações

**Funções:** `start_citation_parsing_pipeline` / `collect_citation_parsing_pipeline`

**Modelo:** `gpt-5.4-mini` (linha 13)

### Fluxo

1. **Seleção:** Busca `Publication` com status `REFERENCES_PARSING` e páginas de referências detectadas

2. **Agrupamento:** Divide o intervalo de páginas de referências em blocos de 4 páginas cada

3. **Envio para IA:**
   - Constrói prompt pedindo estruturação em JSON
   - Campos extraídos: `author`, `title`, `year`, `type`, `university`
   - Envia batch para OpenAI

4. **Coleta dos resultados:**
   - Extrai o array JSON da resposta
   - Antes de resolver autores, normaliza `raw_text` (NFKC, colapsamento de espaços e `casefold`) e busca seu hash global
   - Se o texto bruto já existir, reaproveita a mesma `CitedReference` e cria apenas o vínculo N:M com a publicação atual
   - Apenas para uma referência nova chama `resolve_author_entity()` para associar/desambiguar autores
   - Executa uma transação única: autores, referências, vínculos, status das publicações e status do job são confirmados juntos
   - Exige `batch_job_id`; um job já coletado ou em coleta não é processado novamente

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
| 2 | **PDFs escaneados sem camada de texto** — PDFs com densidade < 150 chars/página são automaticamente encaminhados para o fallback vision (gpt-5.4-mini com imagens). Se o fallback também falhar, status `FAILED_VISION_EMPTY`. PDFs parcialmente digitalizados com texto acima do limiar ainda podem gerar resultados de baixa qualidade. | **Mitigado (com fallback vision)** | Baixa |
| 3 | **Fallback das últimas 20 páginas pode ser insuficiente** — Se a heurística não achar o cabeçalho e o PDF tiver mais de 20 páginas de anexos após as referências, o fallback pode entregar só anexos para a IA, gerando falso positivo. | Aberto | Baixa |
| 4 | **Dependência sequencial das fases** — A Fase 2 depende integralmente do sucesso da Fase 1. Se a Fase 1 falha (status `FAILED_*`), aquele PDF nunca é processado pela Fase 2. Publicações com falha ficam excluídas permanentemente do pipeline. | Aberto (design intencional) | Média |

---

## Fluxo de Dados entre as Fases

```
                          Fase 1 (texto)                          Fase 2
                    ┌──────────────────┐                    ┌──────────────────┐
  PDF ────────────▶ │ extract_pdf_tail │                    │  CitedReference  │
                    └────────┬─────────┘                    │ pending_parsing  │
                             │                              └────────┬─────────┘
                             ▼                                       ▼
                    ┌──────────────────┐                    ┌──────────────────┐
                    │ Densidade OK?    │                    │   IA estrutura   │
                    │   >= 150 ch/pág  │── Sim ──▶ ... ──▶  │  cada citação    │
                    └────────┬─────────┘                    └────────┬─────────┘
                             │ Não                                   │
                             ▼                                       │
                    ┌──────────────────┐                              │
                    │ pdf_pages_to_    │                              │
                    │ images (PyMuPDF) │                              │
                    └────────┬─────────┘                              │
                             ▼                                       │
                    ┌──────────────────┐                              │
                    │ IA vision  [SUS] │                              │
                    │ (chamada única)  │── citations ────────────────▶│
                    └────────┬─────────┘                              │
                             │                                        │
                             ▼                                        ▼
                    ┌──────────────────┐                    ┌──────────────────┐
                    │  CitedReference  │                    │  approved/pending│
                    │  pending_parsing │                    │                  │
                    └──────────────────┘                    └──────────────────┘
```

> **[SUS]** = Suspensão temporária: o envio de batches vision para a OpenAI está desativado. Publicações com densidade baixa recebem apenas log `PENDING_VISION_FALLBACK`.

## Modelos de Dados Envolvidos

- `Publication` — Tese/dissertação com referência ao PDF local
- `CitedReference` — Citação bruta extraída (+ campos estruturados após Fase 2)
- `ReferenceExtractionLog` — Log de status da Fase 1 por publicação
- `CanonicalAuthor` — Autor canônico (entidade única)
- `AuthorAlias` — Variações de nome de um mesmo autor

## Pendências

- [ ] Testar o fluxo completo end-to-end (Fase 1 dispatch → collect → Fase 2 dispatch → collect)
- [ ] Verificar o comportamento do Vision Fallback com o default `approved` de `CitedReference.validation_status`
