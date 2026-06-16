import os
import json
import re
import base64
from typing import Optional
import pdfplumber
import fitz
from math import ceil
from datetime import datetime
from sqlalchemy.orm import Session
from ..database import models
from .ai_handler import AIHandler

# Modelos recomendados na proposta e aprovados pelo usuário
MODEL_PAGE_DETECTOR = "gpt-5.4-nano"
MODEL_CITATION_PARSER = "gpt-5.4-mini"

REFERENCES_HEADER_PATTERNS = [
    re.compile(
        r"^(?:\d+\s*[\.\)\-]\s+|\d+(?:\.\d+)+\s+|\d+\s+)?REFERÊNCIAS\s+BIBLIOGRÁFICAS\s+CONSULTADAS\b",
        re.I | re.MULTILINE,
    ),
    re.compile(
        r"^(?:\d+\s*[\.\)\-]\s+|\d+(?:\.\d+)+\s+|\d+\s+)?REFERÊNCIAS\s+BIBLIOGRÁFICAS\b",
        re.I | re.MULTILINE,
    ),
    re.compile(
        r"^(?:\d+\s*[\.\)\-]\s+|\d+(?:\.\d+)+\s+|\d+\s+)?REFERÊNCIAS\s+CONSULTADAS\b",
        re.I | re.MULTILINE,
    ),
    re.compile(
        r"^(?:\d+\s*[\.\)\-]\s+|\d+(?:\.\d+)+\s+|\d+\s+)?REFERÊNCIAS\b",
        re.I | re.MULTILINE,
    ),
    re.compile(
        r"^(?:\d+\s*[\.\)\-]\s+|\d+(?:\.\d+)+\s+|\d+\s+)?REFERENCIAS\s+BIBLIOGRAFICAS\b",
        re.I | re.MULTILINE,
    ),
    re.compile(
        r"^(?:\d+\s*[\.\)\-]\s+|\d+(?:\.\d+)+\s+|\d+\s+)?REFERENCES\b",
        re.I | re.MULTILINE,
    ),
    re.compile(
        r"^(?:\d+\s*[\.\)\-]\s+|\d+(?:\.\d+)+\s+|\d+\s+)?BIBLIOGRAPHY\b",
        re.I | re.MULTILINE,
    ),
    re.compile(
        r"^(?:\d+\s*[\.\)\-]\s+|\d+(?:\.\d+)+\s+|\d+\s+)?BIBLIOGRAFIA\b",
        re.I | re.MULTILINE,
    ),
]


def find_references_start_page(pages_data: list, max_pages_to_scan: int = 30):
    start_idx = max(0, len(pages_data) - max_pages_to_scan)
    for i in range(len(pages_data) - 1, start_idx - 1, -1):
        page_text = pages_data[i]["text"]
        for pattern in REFERENCES_HEADER_PATTERNS:
            if pattern.search(page_text):
                return i
    return None


def extract_pdf_tail(
    pdf_path: str, tail_pages_limit: int = 20, references_max_scan: Optional[int] = None
) -> list:
    if not pdf_path or not os.path.exists(pdf_path):
        raise FileNotFoundError(
            f"Arquivo PDF não encontrado no caminho especificado: {pdf_path}"
        )

    pages_data = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            total_pages = len(pdf.pages)
            if total_pages == 0:
                return []

            if references_max_scan is None:
                references_max_scan = max(30, ceil(total_pages * 0.30))

            start_page = max(0, total_pages - references_max_scan)

            for i in range(start_page, total_pages):
                page = pdf.pages[i]
                text = page.extract_text() or ""
                cleaned_text = re.sub(
                    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text
                )
                pages_data.append({"page_num": i + 1, "text": cleaned_text.strip()})

            found_idx = find_references_start_page(pages_data, references_max_scan)
            if found_idx is not None:
                return pages_data[found_idx:]

            fallback_start = max(0, len(pages_data) - tail_pages_limit)
            return pages_data[fallback_start:]

    except Exception as e:
        print(f"Erro ao extrair páginas do PDF {pdf_path}: {e}")
        raise e


def build_page_detection_prompt(pages_data: list) -> str:
    """
    Gera o prompt para o modelo nano identificar a faixa de páginas bibliográficas.
    """
    formatted_pages = []
    for p in pages_data:
        formatted_pages.append(f"--- PÁGINA {p['page_num']} ---\n{p['text']}")

    pages_text_block = "\n\n".join(formatted_pages)

    prompt = (
        "Você é um assistente acadêmico especialista em mineração de dados bibliográficos.\n"
        "Abaixo está o texto bruto extraído da seção final de uma tese/dissertação de pós-graduação.\n"
        "Sua tarefa é analisar o fluxo de leitura e identificar em quais páginas a seção de 'Referências' (ou 'Referências Bibliográficas') "
        "efetivamente COMEÇA e onde ela TERMINA.\n\n"
        "REGRAS E DIRETRIZES:\n"
        "1. Identifique as páginas físicas pelas marcações '--- PÁGINA X ---' fornecidas.\n"
        "2. A seção de Referências é uma lista densa de nomes de autores, anos de publicação, títulos e periódicos.\n"
        "3. Ignore sumários, apêndices, anexos ou páginas de dedicatória que venham após o fim da bibliografia.\n"
        "4. IMPORTANTE: Se o cabeçalho 'REFERÊNCIAS' identificado heuristicamente NÃO corresponder "
        "ao início real da seção de referências bibliográficas (falso positivo), "
        'responda com: {"is_valid": false, "reason": "explicação do problema"}.\n'
        "5. Caso contrário, responda RIGOROSAMENTE com um objeto JSON válido contendo "
        "'is_valid': true, 'pagina_inicio' e 'pagina_fim'. Nenhum outro texto deve ser retornado.\n\n"
        f"TEXTO DO DOCUMENTO:\n{pages_text_block}\n\n"
        "RETORNE RIGOROSAMENTE NO FORMATO:\n"
        "{\n"
        '  "is_valid": true,\n'
        '  "pagina_inicio": número,\n'
        '  "pagina_fim": número\n'
        "}"
    )
    return prompt


def build_citation_extraction_prompt(raw_references_block: list) -> str:
    """
    Gera o prompt para o gpt-5.4-mini estruturar um bloco de referências.
    """
    block_size = len(raw_references_block)
    formatted_refs = []
    for idx, ref in enumerate(raw_references_block):
        formatted_refs.append(f"[{idx + 1}] {ref}")

    refs_text_block = "\n".join(formatted_refs)

    prompt = (
        "Você é um minerador de referências acadêmicas especializado na norma ABNT.\n"
        "Abaixo está uma lista de referências bibliográficas extraídas de forma ruidosa (OCR).\n"
        "Sua tarefa é estruturar os campos de cada referência individual e corrigir quaisquer pequenas falhas gramaticais ou "
        "de digitalização ruidosa que encontrar (como letras trocadas por números ou quebras bruscas no meio das palavras).\n\n"
        "REGRAS IMPORTANTES SOBRE O AUTOR:\n"
        "- Algumas referências começam com '__' (ex: '__, A. C. Some title...'). Isto significa que o autor é o MESMO da referência anterior.\n"
        "- Ao processar uma referência com '__', copie o campo 'author' da referência imediatamente anterior para esta referência.\n\n"
        "CAMPOS A EXTRAIR POR REFERÊNCIA:\n"
        f"- index: o número correspondente (1 a {block_size})\n"
        "- author: O nome do autor principal ou autores listados na referência original em caixa alta (ex: 'SOBRENOME, Prenome' ou 'SOBRENOME, P. C.'). Se a referência começar com '__', repita o author da referência anterior.\n"
        "- title: O título principal da obra citada (artigo, livro, tese, capítulo).\n"
        "- year: O ano de publicação citado (inteiro). Se não houver, use null.\n"
        "- type: Classificação exata da citação ('Artigo de Periódico', 'Livro', 'Capítulo de Livro', 'Dissertação/Tese', 'Trabalho em Congresso/Anais', 'Outros').\n"
        "- university: Se for dissertação ou tese, extraia a universidade/instituição mencionada (ex: 'Universidade Federal do Rio de Janeiro'). Se não declarada, use null.\n\n"
        "REGRAS DE RETORNO:\n"
        "1. Retorne as respostas estritamente como um array JSON de objetos contendo os campos listados.\n"
        "2. Não invente informações. Se o campo for ausente, retorne null.\n"
        "3. Preserve a ordem de envio.\n\n"
        f"REFERÊNCIAS BRUTAS A PROCESSAR:\n{refs_text_block}\n\n"
        "RETORNE APENAS O ARRAY JSON."
    )
    return prompt


def segment_references_into_blocks(raw_text: str) -> list:
    """
    Heurística local otimizada para segmentar o bloco de referências em strings de citações
    individuais (para empacotamento de 30 em 30).
    Suporta ampla variedade de marcadores tradicionais e antigos (anos 1970), incluindo
    numerações, traços de repetição de autor, algarismos romanos, parênteses e marcadores de lista.
    """
    if not raw_text or not raw_text.strip():
        return []

    # Limpeza primária de quebras de linha ruidosas dentro de uma mesma referência
    text_clean = re.sub(
        r"(?<!\n)\n(?!\n)", " ", raw_text
    )  # Junta linhas adjacentes soltas

    lines = text_clean.split("\n")
    citations = []
    current_cit = ""

    for line in lines:
        line_strip = line.strip()
        if not line_strip:
            continue

        is_new_cit = False

        # 1. Autor em Caixa Alta (Padrão ABNT Moderno): ex "SILVA, J." ou "SILVA, Joao" ou "SOUZA-FILHO, A."
        if re.match(r"^[A-ZÀ-Ú]{3,}(?:\-[A-ZÀ-Ú]+)?\s*,", line_strip):
            is_new_cit = True

        # 2. Autor em Caixa Mista (Padrão Clássico/Antigo): ex "Silva, J." ou "De Souza, A." ou "Melo, Antonio"
        elif re.match(r"^[A-ZÀ-Ú][a-zà-ú]+(?:\s+[A-ZÀ-Úa-zà-ú]+)*\s*,", line_strip):
            is_new_cit = True

        # 3. Marcador de Repetição de Autor (muito comum em docs antigos): ex "______." ou "------." ou "___"
        elif re.match(r"^[\-_]{3,}", line_strip):
            is_new_cit = True

        # 4. Numeração em colchetes ou parênteses: ex "[1]", "[01]", "(1)", "(01)"
        elif re.match(r"^[\(\[]\s*\d+\s*[\)\]]", line_strip):
            is_new_cit = True

        # 5. Numeração simples seguida de ponto, parêntese ou traço: ex "1.", "01.", "1)", "1 -"
        elif re.match(r"^\d+\s*[\.\)\-]\s*[A-ZÀ-Úa-zà-ú]", line_strip):
            is_new_cit = True

        # 6. Algarismos Romanos seguidos de ponto (comum em listas antigas estruturadas): ex "I.", "II.", "IV."
        elif re.match(r"^(?:[IVXLCDMivxlcdm]+)\.\s+[A-ZÀ-Úa-zà-ú]", line_strip):
            is_new_cit = True

        # 7. Marcadores de lista física/bullet: ex "- ", "* ", "• " seguido de uma provável referência
        elif re.match(r"^(?:\*|\-|•)\s+[A-ZÀ-Úa-zà-ú]", line_strip):
            is_new_cit = True

        if is_new_cit and current_cit:
            citations.append(current_cit.strip())
            current_cit = line_strip
        else:
            if current_cit:
                current_cit = current_cit + " " + line_strip
            else:
                current_cit = line_strip

    if current_cit:
        citations.append(current_cit.strip())

    return citations


def pdf_pages_to_images(pdf_path: str, page_indices: list, dpi: int = 72) -> list:
    """
    Converte páginas específicas de um PDF para imagens JPEG em base64.
    Retorna lista de {"page_num": int, "base64": str}.
    """
    images = []
    try:
        doc = fitz.open(pdf_path)
        for idx in page_indices:
            if idx < 0 or idx >= len(doc):
                continue
            page = doc[idx]
            pixmap = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY)
            jpeg_bytes = pixmap.tobytes("jpeg")
            images.append(
                {
                    "page_num": idx + 1,
                    "base64": base64.b64encode(jpeg_bytes).decode("utf-8"),
                }
            )
        doc.close()
    except Exception as e:
        print(f"Erro ao converter páginas do PDF {pdf_path} para imagens: {e}")
        raise e
    return images


def build_vision_detection_prompt(page_images: list) -> str:
    """
    Gera o prompt para o modelo vision identificar a faixa de páginas bibliográficas
    e extrair as citações diretamente das imagens.
    """
    image_instructions = []
    for img in page_images:
        image_instructions.append(f"--- PÁGINA {img['page_num']} ---")

    pages_label_block = "\n".join(image_instructions)

    prompt = (
        "Você é um assistente acadêmico especialista em mineração de dados bibliográficos.\n"
        "Abaixo estão imagens das páginas finais de uma tese/dissertação de pós-graduação.\n\n"
        "Sua tarefa é DUPLA:\n"
        "1. IDENTIFICAR a faixa de páginas que contém a seção de 'Referências' (ou 'Referências Bibliográficas').\n"
        "2. EXTRAIR o texto bruto de CADA referência bibliográfica encontrada nessas páginas.\n\n"
        "REGRAS E DIRETRIZES:\n"
        "1. Identifique as páginas físicas pelas marcações '--- PÁGINA X ---' fornecidas.\n"
        "2. A seção de Referências é uma lista densa de nomes de autores, anos de publicação, títulos e periódicos.\n"
        "3. Ignore sumários, apêndices, anexos ou páginas de dedicatória que venham após o fim da bibliografia.\n"
        "4. IMPORTANTE: Se NÃO houver seção de referências bibliográficas visível nas imagens, "
        'responda com: {"is_valid": false, "reason": "explicação do problema"}.\n'
        "5. Para cada referência encontrada, extraia o texto EXATAMENTE como aparece na imagem. "
        "Não corrija erros de OCR — preserve o texto original.\n"
        "6. Caso contrário, responda RIGOROSAMENTE com um objeto JSON válido contendo "
        "'is_valid': true, 'pagina_inicio', 'pagina_fim' e 'citations' (array de strings).\n\n"
        f"LABELS DAS PÁGINAS:\n{pages_label_block}\n\n"
        "RETORNE RIGOROSAMENTE NO FORMATO:\n"
        "{\n"
        '  "is_valid": true,\n'
        '  "pagina_inicio": número,\n'
        '  "pagina_fim": número,\n'
        '  "citations": ["texto da referência 1", "texto da referência 2"]\n'
        "}"
    )
    return prompt


def create_vision_fallback_batch_file(
    data_list: list, filename: str = "batch_visionfallback.jsonl"
) -> str:
    """
    Cria o arquivo JSONL para o fallback vision (gpt-5.4-mini com visão).
    data_list: [{"publication_id": int, "page_images": list}]
    Cada page_images item: {"page_num": int, "base64": str}
    """
    with open(filename, "w", encoding="utf-8") as f:
        for item in data_list:
            pub_id = item["publication_id"]
            page_images = item["page_images"]
            prompt = build_vision_detection_prompt(page_images)

            content: list = [{"type": "text", "text": prompt}]
            for img in page_images:
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{img['base64']}",
                            "detail": "low",
                        },
                    }
                )

            request = {
                "custom_id": f"visionfallback_{pub_id}",
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": {
                    "model": MODEL_CITATION_PARSER,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Você é um assistente de extração de metadados acadêmicos.",
                        },
                        {"role": "user", "content": content},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.0,
                },
            }
            f.write(json.dumps(request, ensure_ascii=False) + "\n")

    return filename


def start_vision_fallback_pipeline(db: Session, vision_candidates: list) -> dict:
    """
    Inicia o fallback vision para publicações com PDF escaneado.
    vision_candidates: [{"publication_id": int, "pdf_path": str, "page_indices": list[int]}]
    """
    if not vision_candidates:
        return {"status": "info", "message": "Nenhum candidato para fallback vision."}

    ai = AIHandler()
    if not ai.client:
        return {"status": "error", "message": "Cliente OpenAI não configurado."}

    data_list = []
    skipped_count = 0

    for candidate in vision_candidates:
        pub_id = candidate["publication_id"]
        pdf_path = candidate["pdf_path"]
        page_indices = candidate["page_indices"]

        try:
            page_images = pdf_pages_to_images(pdf_path, page_indices, dpi=72)
            if not page_images:
                log = models.ReferenceExtractionLog(
                    publication_id=pub_id,
                    status="FAILED_VISION_EMPTY",
                    error_message="Falha ao converter páginas do PDF para imagens.",
                )
                db.add(log)
                skipped_count += 1
                continue

            data_list.append({"publication_id": pub_id, "page_images": page_images})

            log = models.ReferenceExtractionLog(
                publication_id=pub_id,
                status="PENDING_VISION_FALLBACK",
                error_message=f"Enviado para fallback vision com {len(page_images)} imagens.",
            )
            db.add(log)
        except Exception as e:
            log = models.ReferenceExtractionLog(
                publication_id=pub_id,
                status="FAILED_VISION_EMPTY",
                error_message=f"Erro técnico ao preparar fallback vision: {str(e)}",
            )
            db.add(log)
            skipped_count += 1

    db.commit()

    if not data_list:
        return {
            "status": "info",
            "message": f"Nenhum lote vision gerado. {skipped_count} publicações com falha.",
        }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"batch_visionfallback_{timestamp}.jsonl"
    file_path = create_vision_fallback_batch_file(data_list, filename=filename)

    try:
        with open(file_path, "rb") as f:
            openai_file = ai.client.files.create(file=f, purpose="batch")

        batch_job = ai.client.batches.create(
            input_file_id=openai_file.id,
            endpoint="/v1/chat/completions",
            completion_window="24h",
        )

        with open("last_batch_visionfallback_id.txt", "w") as f:
            f.write(batch_job.id)

        return {
            "status": "success",
            "message": "Job de fallback vision enviado.",
            "batch_id": batch_job.id,
            "submitted_count": len(data_list),
            "skipped_count": skipped_count,
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Falha ao iniciar fallback vision: {str(e)}",
        }


def collect_vision_fallback_pipeline(
    db: Session, batch_id: Optional[str] = None
) -> dict:
    """
    Coleta os resultados do fallback vision, insere CitedReference direto
    (sem re-leitura do PDF, pois as citações já vêm do LLM).
    """
    if not batch_id:
        if os.path.exists("last_batch_visionfallback_id.txt"):
            with open("last_batch_visionfallback_id.txt", "r") as f:
                batch_id = f.read().strip()
        else:
            return {
                "status": "error",
                "message": "Nenhum ID de lote vision fallback encontrado.",
            }

    ai = AIHandler()
    if not ai.client:
        return {"status": "error", "message": "Cliente OpenAI não configurado."}

    try:
        job = ai.client.batches.retrieve(batch_id)
    except Exception as e:
        return {
            "status": "error",
            "message": f"Erro ao consultar lote vision: {str(e)}",
        }

    if job.status != "completed":
        return {
            "status": "info",
            "message": f"Lote vision fallback em status: {job.status}.",
        }

    try:
        results_jsonl = ai.get_batch_results(job.output_file_id)

        success_count = 0
        total_references_inserted = 0

        for line in results_jsonl:
            if not line.strip():
                continue
            res = json.loads(line)
            custom_id = res.get("custom_id")
            if not custom_id or "response" not in res:
                continue

            pub_id = int(custom_id.replace("visionfallback_", ""))
            response_body = res["response"].get("body", {})

            try:
                message_content = response_body["choices"][0]["message"]["content"]
                json_match = re.search(r"\{.*\}", message_content, re.DOTALL)
                if json_match:
                    meta_data = json.loads(json_match.group(0))
                else:
                    meta_data = json.loads(message_content)

                if not meta_data.get("is_valid", True):
                    log = models.ReferenceExtractionLog(
                        publication_id=pub_id,
                        status="FAILED_VISION_EMPTY",
                        error_message=meta_data.get(
                            "reason",
                            "IA vision rejeitou: seção de referências não encontrada.",
                        ),
                    )
                    db.add(log)
                    continue

                citations = meta_data.get("citations", [])
            except Exception as e:
                log = models.ReferenceExtractionLog(
                    publication_id=pub_id,
                    status="FAILED_VISION_EMPTY",
                    error_message=f"Resposta vision inválida ou corrompida: {str(e)}",
                )
                db.add(log)
                continue

            if not citations:
                log = models.ReferenceExtractionLog(
                    publication_id=pub_id,
                    status="FAILED_VISION_EMPTY",
                    error_message="Fallback vision retornou is_valid=true mas sem citações.",
                )
                db.add(log)
                continue

            for ref_text in citations:
                if not ref_text or len(ref_text.strip()) < 15:
                    continue
                new_ref = models.CitedReference(
                    publication_id=pub_id,
                    raw_text=ref_text.strip(),
                    validation_status="pending_parsing",
                )
                db.add(new_ref)
                total_references_inserted += 1

            log = models.ReferenceExtractionLog(
                publication_id=pub_id, status="SUCCESS", error_message=None
            )
            db.add(log)
            success_count += 1

        db.commit()
        return {
            "status": "success",
            "message": f"Fallback vision concluído: {success_count} PDFs processados. {total_references_inserted} referências inseridas.",
        }
    except Exception as e:
        db.rollback()
        return {
            "status": "error",
            "message": f"Erro grave ao coletar fallback vision: {str(e)}",
        }


def create_page_detection_batch_file(
    data_list: list, filename: str = "batch_page_detection.jsonl"
) -> str:
    """
    Cria o arquivo JSONL para a fase 1 (gpt-5.4-nano)
    data_list: [{"publication_id": int, "pages_data": list}]
    """
    with open(filename, "w", encoding="utf-8") as f:
        for item in data_list:
            pub_id = item["publication_id"]
            prompt = build_page_detection_prompt(item["pages_data"])

            request = {
                "custom_id": f"pagedetect_{pub_id}",
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": {
                    "model": MODEL_PAGE_DETECTOR,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Você é um assistente de extração de metadados acadêmicos.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.0,
                },
            }
            f.write(json.dumps(request, ensure_ascii=False) + "\n")

    return filename


def create_citation_parser_batch_file(
    data_list: list, filename: str = "batch_citation_parser.jsonl"
) -> str:
    """
    Cria o arquivo JSONL para a fase 2 (gpt-5.4-mini)
    data_list: [{"publication_id": int, "start_offset": int, "citations_block": list}]
    """
    with open(filename, "w", encoding="utf-8") as f:
        for item in data_list:
            pub_id = item["publication_id"]
            start_offset = item["start_offset"]
            prompt = build_citation_extraction_prompt(item["citations_block"])

            request = {
                "custom_id": f"citparse_{pub_id}_{start_offset}",
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": {
                    "model": MODEL_CITATION_PARSER,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Você é um assistente de extração de metadados acadêmicos.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.0,
                },
            }
            f.write(json.dumps(request, ensure_ascii=False) + "\n")

    return filename


def resolve_author_entity(db: Session, raw_author: str) -> tuple:
    """
    Resolve a citação para um CanonicalAuthor existente ou cria um novo.
    Retorna: (canonical_author_id, validation_needed_flag)
    """
    if not raw_author or not raw_author.strip():
        return None, False

    cleaned_name = raw_author.strip().upper()

    # 1. Verifica correspondência exata de nome canônico
    exact_canonical = (
        db.query(models.CanonicalAuthor)
        .filter(models.CanonicalAuthor.canonical_name == raw_author.strip())
        .first()
    )
    if exact_canonical:
        return exact_canonical.id, False

    # 2. Verifica correspondência em Aliases
    alias = (
        db.query(models.AuthorAlias)
        .filter(models.AuthorAlias.alias_name == raw_author.strip())
        .first()
    )
    if alias:
        return alias.canonical_author_id, False

    # 3. Lógica de detecção de ambiguidade (iniciais de prenome)
    # Ex: CONTI, A. ou CONTI, A. C.
    match = re.match(r"^([A-Z\-\s]+),\s+([A-Z])\.?$", cleaned_name)
    if match:
        surname = match.group(1).strip()
        initial = match.group(2)

        # Procura autores canônicos com o mesmo sobrenome e cuja primeira letra do prenome bata
        candidates = db.query(models.CanonicalAuthor).all()
        matching_candidates = []
        for c in candidates:
            c_upper = c.canonical_name.upper()
            c_match = re.match(r"^([A-Z\-\s]+),\s+([A-Z])", c_upper)
            if c_match:
                c_surname = c_match.group(1).strip()
                c_initial = c_match.group(2)
                if c_surname == surname and c_initial == initial:
                    matching_candidates.append(c)

        if len(matching_candidates) > 1:
            # Conflito de ambiguidade detectado (ex: CONTI, Alana e CONTI, Amanda)
            chosen = matching_candidates[0]
            chosen.validation_need = 1
            db.commit()
            return chosen.id, True
        elif len(matching_candidates) == 1:
            # Apenas um candidato correspondente. Associa e insere como alias próprio
            chosen = matching_candidates[0]
            try:
                new_alias = models.AuthorAlias(
                    canonical_author_id=chosen.id, alias_name=raw_author.strip()
                )
                db.add(new_alias)
                db.commit()
            except Exception:
                db.rollback()
            return chosen.id, False

    # 4. Caso contrário, cria um novo autor canônico e registra seu alias próprio
    try:
        new_author = models.CanonicalAuthor(
            canonical_name=raw_author.strip(), validation_need=0
        )
        db.add(new_author)
        db.commit()

        new_alias = models.AuthorAlias(
            canonical_author_id=new_author.id, alias_name=raw_author.strip()
        )
        db.add(new_alias)
        db.commit()
        return new_author.id, False
    except Exception:
        db.rollback()
        # Fallback de segurança contra colisões
        fallback = (
            db.query(models.CanonicalAuthor)
            .filter(models.CanonicalAuthor.canonical_name == raw_author.strip())
            .first()
        )
        if fallback:
            return fallback.id, False
        return None, False


def collect_citation_detection_results(
    db: Session,
    text_batch_id: Optional[str] = None,
    vision_batch_id: Optional[str] = None,
) -> dict:
    """
    Coleta consolidada da Fase 1: resultados do pipeline de texto E do fallback vision.
    Retorna um único resposta com os dois resultados.
    """
    # 1. Coleta do pipeline de texto
    text_result = collect_page_detection_pipeline(db, batch_id=text_batch_id)

    # 2. Coleta do fallback vision (se existir batch)
    vision_result = None
    vision_file = "last_batch_visionfallback_id.txt"
    if vision_batch_id or os.path.exists(vision_file):
        vision_result = collect_vision_fallback_pipeline(db, batch_id=vision_batch_id)

    # 3. Consolidação
    statuses = [text_result.get("status")]
    if vision_result:
        statuses.append(vision_result.get("status"))

    if "error" in statuses:
        consolidated_status = "error"
    elif "success" in statuses:
        consolidated_status = "success"
    else:
        consolidated_status = "info"

    messages = []
    if text_result.get("message"):
        messages.append(f"Texto: {text_result['message']}")
    if vision_result and vision_result.get("message"):
        messages.append(f"Vision: {vision_result['message']}")

    return {
        "status": consolidated_status,
        "message": " | ".join(messages)
        if messages
        else "Nenhum resultado da Fase 1 disponível.",
        "text_result": text_result,
        "vision_result": vision_result,
    }


def start_page_detection_pipeline(db: Session, limit: Optional[int] = None) -> dict:
    """
    Inicia a Fase 1: Identificação da faixa de páginas bibliográficas via gpt-5.4-nano.
    Busca publicações que tenham PDFs locais válidos e não tenham log de extração bem-sucedida ou ativa.
    """
    # Publicações com PDFs baixados e sem log concluído ou ativo
    logs_subquery = db.query(models.ReferenceExtractionLog.publication_id)
    query = db.query(models.Publication).filter(
        models.Publication.caminho_local.isnot(None),
        models.Publication.caminho_local != "",
        models.Publication.caminho_local.like("C:\\Users\\Premiersoft%"),
        ~models.Publication.id.in_(logs_subquery),
    )

    if limit:
        query = query.limit(limit)

    publications = query.all()
    if not publications:
        return {
            "status": "info",
            "message": "Nenhum PDF pendente de análise de referências encontrado.",
        }

    data_list = []
    vision_candidates = []
    skipped_count = 0

    for pub in publications:
        pdf_path = pub.caminho_local
        if not os.path.exists(pdf_path):
            # Se o arquivo não existir fisicamente, cria um log de falha e ignora
            log = models.ReferenceExtractionLog(
                publication_id=pub.id,
                status="FAILED_OCR_EMPTY",
                error_message=f"Arquivo PDF não existe no caminho local registrado: {pdf_path}",
            )
            db.add(log)
            skipped_count += 1
            continue

        try:
            pages_data = extract_pdf_tail(pdf_path, tail_pages_limit=20)
            if not pages_data:
                log = models.ReferenceExtractionLog(
                    publication_id=pub.id,
                    status="FAILED_OCR_EMPTY",
                    error_message="O PDF foi aberto, mas nenhuma página textual foi extraída (OCR inexistente ou corrompido).",
                )
                db.add(log)
                skipped_count += 1
                continue

            total_chars = sum(len(p["text"]) for p in pages_data)
            avg_chars_per_page = total_chars / len(pages_data)
            if avg_chars_per_page < 150:
                # Fallback vision: calcula índices das páginas do tail (mesma fórmula)
                try:
                    with pdfplumber.open(pdf_path) as pdf_check:
                        total_pgs = len(pdf_check.pages)
                    refs_max = max(30, ceil(total_pgs * 0.30))
                    start_idx = max(0, total_pgs - refs_max)
                    page_indices = list(range(start_idx, total_pgs))
                except Exception:
                    page_indices = list(
                        range(max(0, len(pages_data) - 20), len(pages_data))
                    )

                vision_candidates.append(
                    {
                        "publication_id": pub.id,
                        "pdf_path": pdf_path,
                        "page_indices": page_indices,
                    }
                )
                skipped_count += 1
                continue

            data_list.append({"publication_id": pub.id, "pages_data": pages_data})
        except Exception as e:
            log = models.ReferenceExtractionLog(
                publication_id=pub.id,
                status="FAILED_OCR_EMPTY",
                error_message=f"Falha técnica ao tentar ler o PDF: {str(e)}",
            )
            db.add(log)
            skipped_count += 1

    db.commit()

    # Aciona fallback vision para PDFs escaneados
    vision_result = None
    if vision_candidates:
        vision_result = start_vision_fallback_pipeline(db, vision_candidates)

    if not data_list:
        result_msg = f"{skipped_count} publicações processadas."
        if vision_result:
            result_msg += f" Fallback vision: {vision_result.get('message', '')}"
        return {
            "status": "info",
            "message": result_msg,
            "vision_fallback": vision_result,
        }

    # Salva o arquivo de lote JSONL
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"batch_pagedetect_{timestamp}.jsonl"
    file_path = create_page_detection_batch_file(data_list, filename=filename)

    # Inicializa o AIHandler e dispara o job de Batch na OpenAI
    ai = AIHandler()
    if not ai.client:
        return {
            "status": "error",
            "message": "Cliente OpenAI não configurado. Verifique o .env.",
        }

    try:
        # Faz upload e inicia o Batch Job no endpoint de Chat
        with open(file_path, "rb") as f:
            openai_file = ai.client.files.create(file=f, purpose="batch")

        batch_job = ai.client.batches.create(
            input_file_id=openai_file.id,
            endpoint="/v1/chat/completions",
            completion_window="24h",
        )

        # Salva o ID do lote de detecção
        with open("last_batch_pagedetect_id.txt", "w") as f:
            f.write(batch_job.id)

        return {
            "status": "success",
            "message": "Job de lote para detecção de páginas de referências enviado.",
            "batch_id": batch_job.id,
            "submitted_count": len(data_list),
            "skipped_count": skipped_count,
            "vision_fallback": vision_result,
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Falha ao iniciar o processamento em lote da OpenAI: {str(e)}",
        }


def collect_page_detection_pipeline(
    db: Session, batch_id: Optional[str] = None
) -> dict:
    """
    Coleta os resultados da Fase 1, lê a faixa de páginas detectada de cada PDF,
    e divide-as em referências brutas salvas no banco (CitedReference) prontas para a Fase 2.
    """
    if not batch_id:
        if os.path.exists("last_batch_pagedetect_id.txt"):
            with open("last_batch_pagedetect_id.txt", "r") as f:
                batch_id = f.read().strip()
        else:
            return {
                "status": "error",
                "message": "Nenhum ID de lote ativo de detecção de páginas encontrado.",
            }

    ai = AIHandler()
    if not ai.client:
        return {"status": "error", "message": "Cliente OpenAI não configurado."}

    try:
        job = ai.client.batches.retrieve(batch_id)
    except Exception as e:
        return {"status": "error", "message": f"Erro ao consultar o lote: {str(e)}"}

    if job.status != "completed":
        return {
            "status": "info",
            "message": f"O lote de detecção de páginas está em status: {job.status}.",
        }

    try:
        # Baixa os resultados
        results_jsonl = ai.get_batch_results(job.output_file_id)

        success_count = 0
        total_references_inserted = 0

        for line in results_jsonl:
            if not line.strip():
                continue
            res = json.loads(line)
            custom_id = res.get("custom_id")
            if not custom_id or "response" not in res:
                continue

            pub_id = int(custom_id.replace("pagedetect_", ""))
            response_body = res["response"].get("body", {})

            try:
                message_content = response_body["choices"][0]["message"]["content"]
                json_match = re.search(r"\{.*\}", message_content, re.DOTALL)
                if json_match:
                    meta_data = json.loads(json_match.group(0))
                else:
                    meta_data = json.loads(message_content)

                if not meta_data.get("is_valid", True):
                    log = models.ReferenceExtractionLog(
                        publication_id=pub_id,
                        status="FAILED_PARSING",
                        error_message=meta_data.get(
                            "reason",
                            "IA rejeitou o trecho: não corresponde ao início real da seção de referências.",
                        ),
                    )
                    db.add(log)
                    continue

                start_p = int(meta_data.get("pagina_inicio"))
                end_p = int(meta_data.get("pagina_fim"))
            except Exception as e:
                log = models.ReferenceExtractionLog(
                    publication_id=pub_id,
                    status="FAILED_PARSING",
                    error_message=f"O modelo retornou uma estrutura de página inválida ou corrompida: {str(e)}",
                )
                db.add(log)
                continue

            pub = (
                db.query(models.Publication)
                .filter(models.Publication.id == pub_id)
                .first()
            )
            if not pub or not os.path.exists(pub.caminho_local):
                continue

            # Abre o PDF e lê a faixa exata
            try:
                full_references_text = ""
                with pdfplumber.open(pub.caminho_local) as pdf:
                    total_pages = len(pdf.pages)
                    # Ajusta as páginas aos limites reais do PDF por segurança
                    start_idx = max(0, min(start_p - 1, total_pages - 1))
                    end_idx = max(0, min(end_p - 1, total_pages - 1))

                    for idx in range(start_idx, end_idx + 1):
                        raw_text = pdf.pages[idx].extract_text() or ""
                        cleaned_text = re.sub(
                            r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", raw_text
                        )
                        full_references_text += cleaned_text + "\n"

                if not full_references_text.strip():
                    log = models.ReferenceExtractionLog(
                        publication_id=pub_id,
                        status="FAILED_OCR_EMPTY",
                        error_message="A faixa de páginas detectada está textualmente vazia.",
                    )
                    db.add(log)
                    continue

                # Divide o bloco de referências em citações brutas individuais
                raw_citations = segment_references_into_blocks(full_references_text)

                if not raw_citations:
                    log = models.ReferenceExtractionLog(
                        publication_id=pub_id,
                        status="FAILED_NO_HEADER",
                        error_message="Nenhuma citação bibliográfica foi segmentada no bloco de páginas.",
                    )
                    db.add(log)
                    continue

                # Insere cada citação bruta na tabela, pendente de estruturação
                for ref_text in raw_citations:
                    if (
                        len(ref_text.strip()) < 15
                    ):  # Filtra ruídos de rodapés ou números órfãos
                        continue
                    new_ref = models.CitedReference(
                        publication_id=pub_id,
                        raw_text=ref_text.strip(),
                        validation_status="pending_parsing",  # Pronta para a Fase 2!
                    )
                    db.add(new_ref)
                    total_references_inserted += 1

                # Loga o sucesso da extração
                log = models.ReferenceExtractionLog(
                    publication_id=pub_id, status="SUCCESS", error_message=None
                )
                db.add(log)
                success_count += 1

            except Exception as e:
                log = models.ReferenceExtractionLog(
                    publication_id=pub_id,
                    status="FAILED_PARSING",
                    error_message=f"Erro interno de leitura durante a extração física: {str(e)}",
                )
                db.add(log)

        db.commit()
        return {
            "status": "success",
            "message": f"Fase 1 concluída com sucesso para {success_count} PDFs. {total_references_inserted} referências brutas inseridas.",
        }
    except Exception as e:
        db.rollback()
        return {
            "status": "error",
            "message": f"Erro grave ao processar resultados da Fase 1: {str(e)}",
        }


CHUNK_SIZE = 30


def start_citation_parsing_pipeline(db: Session, limit_citations: int = 1500) -> dict:
    """
    Inicia a Fase 2: Estruturação das citações bibliográficas brutas em blocos de até 30
    via gpt-5.4-mini. Citações com autor '__' (repetição do autor anterior) são absorvidas
    pelo bloco anterior para não quebrar a referência de autor.
    """
    # Busca citações com status "pending_parsing", ordenadas por id
    pending = (
        db.query(models.CitedReference)
        .filter(models.CitedReference.validation_status == "pending_parsing")
        .order_by(models.CitedReference.id)
        .limit(limit_citations)
        .all()
    )

    if not pending:
        return {
            "status": "info",
            "message": "Nenhuma referência com status 'pending_parsing' no banco de dados.",
        }

    # Agrupa referências por publicação
    citations_by_pub = {}
    for ref in pending:
        if ref.publication_id not in citations_by_pub:
            citations_by_pub[ref.publication_id] = []
        citations_by_pub[ref.publication_id].append(ref)

    # Cria lotes com lógica de absorção de '__'
    data_list = []
    for pub_id, refs in citations_by_pub.items():
        i = 0
        while i < len(refs):
            # Inicia um novo chunk com a citação atual
            chunk = [refs[i]]
            i += 1

            # Preenche até CHUNK_SIZE, mas para se a próxima citação começa com "__"
            while len(chunk) < CHUNK_SIZE and i < len(refs):
                next_text = refs[i].raw_text.strip()
                if next_text.startswith("__"):
                    # Citação "__" pertence ao chunk atual (herda o autor)
                    chunk.append(refs[i])
                    i += 1
                else:
                    break

            # Se a próxima citação começa com "__", absorve ela e todas as
            # citações "__" subsequentes para não quebrar a referência de autor
            while i < len(refs) and refs[i].raw_text.strip().startswith("__"):
                chunk.append(refs[i])
                i += 1

            start_offset = i - len(chunk)
            raw_texts = [r.raw_text for r in chunk]
            data_list.append(
                {
                    "publication_id": pub_id,
                    "start_offset": start_offset,
                    "citations_block": raw_texts,
                }
            )

    # Salva o arquivo de lote JSONL
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"batch_citparse_{timestamp}.jsonl"
    file_path = create_citation_parser_batch_file(data_list, filename=filename)

    ai = AIHandler()
    if not ai.client:
        return {"status": "error", "message": "Cliente OpenAI não configurado."}

    try:
        # Faz upload e inicia o Batch Job no endpoint de Chat
        with open(file_path, "rb") as f:
            openai_file = ai.client.files.create(file=f, purpose="batch")

        batch_job = ai.client.batches.create(
            input_file_id=openai_file.id,
            endpoint="/v1/chat/completions",
            completion_window="24h",
        )

        # Salva o ID do lote de parsing
        with open("last_batch_citparse_id.txt", "w") as f:
            f.write(batch_job.id)

        # Marcamos as referências enviadas temporariamente
        for ref in pending:
            ref.validation_status = "processing_batch"
        db.commit()

        return {
            "status": "success",
            "message": "Job de lote para estruturação de citações enviado.",
            "batch_id": batch_job.id,
            "submitted_blocks": len(data_list),
            "submitted_citations": len(pending),
        }
    except Exception as e:
        # Reverte status das citações
        for ref in pending:
            ref.validation_status = "pending_parsing"
        db.commit()
        return {
            "status": "error",
            "message": f"Falha ao iniciar o processamento em lote da OpenAI: {str(e)}",
        }


def collect_citation_parsing_pipeline(
    db: Session, batch_id: Optional[str] = None
) -> dict:
    """
    Coleta os resultados da Fase 2, extrai as referências estruturadas pelo gpt-5.4-mini,
    realiza a resolução de entidades (desambiguação de autores) e salva os dados consolidados.
    """
    if not batch_id:
        if os.path.exists("last_batch_citparse_id.txt"):
            with open("last_batch_citparse_id.txt", "r") as f:
                batch_id = f.read().strip()
        else:
            return {
                "status": "error",
                "message": "Nenhum ID de lote ativo de parsing de citações encontrado.",
            }

    ai = AIHandler()
    if not ai.client:
        return {"status": "error", "message": "Cliente OpenAI não configurado."}

    try:
        job = ai.client.batches.retrieve(batch_id)
    except Exception as e:
        return {"status": "error", "message": f"Erro ao consultar o lote: {str(e)}"}

    if job.status != "completed":
        return {
            "status": "info",
            "message": f"O lote de parsing de citações está em status: {job.status}.",
        }

    try:
        results_jsonl = ai.get_batch_results(job.output_file_id)

        success_count = 0
        ambiguity_count = 0

        for line in results_jsonl:
            if not line.strip():
                continue
            res = json.loads(line)
            custom_id = res.get("custom_id")
            if not custom_id or "response" not in res:
                continue

            parts = custom_id.split("_")
            pub_id = int(parts[1])
            start_offset = int(parts[2])

            response_body = res["response"].get("body", {})

            try:
                message_content = response_body["choices"][0]["message"]["content"]
                json_match = re.search(r"\[.*\]", message_content, re.DOTALL)
                if json_match:
                    structured_block = json.loads(json_match.group(0))
                else:
                    block_dict = json.loads(message_content)
                    if isinstance(block_dict, dict):
                        structured_block = next(
                            (v for v in block_dict.values() if isinstance(v, list)), []
                        )
                    else:
                        structured_block = block_dict
            except Exception as e:
                print(
                    f"Erro ao ler JSON de citações estruturadas para pub {pub_id}, offset {start_offset}: {e}"
                )
                continue

            db_references = (
                db.query(models.CitedReference)
                .filter(
                    models.CitedReference.publication_id == pub_id,
                    models.CitedReference.validation_status == "processing_batch",
                )
                .all()
            )

            for item in structured_block:
                try:
                    idx_in_block = int(item.get("index", 1)) - 1
                    overall_idx = start_offset + idx_in_block

                    if overall_idx < len(db_references):
                        ref_record = db_references[overall_idx]

                        ref_record.parsed_title = item.get("title")
                        ref_record.parsed_year = item.get("year")
                        ref_record.publication_type = item.get("type", "Outros")
                        ref_record.university = item.get("university")

                        raw_author = item.get("author")
                        author_id, is_ambiguous = resolve_author_entity(db, raw_author)

                        ref_record.canonical_author_id = author_id
                        if is_ambiguous:
                            ref_record.validation_status = "pending"
                            ambiguity_count += 1
                        else:
                            ref_record.validation_status = "approved"

                        success_count += 1
                except Exception as e:
                    print(f"Erro ao atualizar citação individual no banco: {e}")
                    continue

        leftovers = (
            db.query(models.CitedReference)
            .filter(models.CitedReference.validation_status == "processing_batch")
            .all()
        )
        for ref in leftovers:
            ref.validation_status = "pending_parsing"

        db.commit()
        return {
            "status": "success",
            "message": f"Processamento concluído. {success_count} citações estruturadas. {ambiguity_count} ambiguidades detectadas.",
        }
    except Exception as e:
        db.rollback()
        return {"status": "error", "message": f"Erro grave ao coletar Fase 2: {str(e)}"}
