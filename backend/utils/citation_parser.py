import os
import io
import json
import re
import base64
import requests
from typing import Optional
import pdfplumber
import fitz
from math import ceil
from datetime import datetime
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session
from ..database import models, crud
from .reference_identity import normalize_raw_text, raw_text_hash
from .ai_handler import AIHandler

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def get_pdf_bytes(pdf_path_or_url: str) -> bytes:
    """
    Obtém os bytes do PDF. Se for uma URL (http:// ou https://), realiza requisição HTTP GET.
    Se for um caminho de arquivo local existente (fallback), lê o arquivo diretamente.
    """
    if not pdf_path_or_url:
        raise ValueError("Caminho ou URL do PDF não fornecido.")

    if pdf_path_or_url.startswith("http://") or pdf_path_or_url.startswith("https://"):
        response = requests.get(pdf_path_or_url, headers=DEFAULT_HEADERS, timeout=30)
        response.raise_for_status()
        return response.content
    else:
        if os.path.exists(pdf_path_or_url):
            with open(pdf_path_or_url, "rb") as f:
                return f.read()
        else:
            raise FileNotFoundError(f"Arquivo local não encontrado: {pdf_path_or_url}")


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
    pdf_bytes = get_pdf_bytes(pdf_path)

    pages_data = []
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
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


def build_citation_extraction_prompt(raw_references_text: str) -> str:
    """
    Gera o prompt para o gpt-5.4-mini segmentar e estruturar um bloco de texto cru
    de referências bibliográficas numa única passada.
    """
    prompt = (
        "Você é um minerador de referências acadêmicas especializado na norma ABNT.\n"
        "Abaixo está o texto bruto extraído das páginas de referências bibliográficas de uma tese/dissertação.\n"
        "O texto pode conter múltiplas referências misturadas, com quebras de linha, erros de OCR "
        "e formatação irregular.\n\n"
        "Sua tarefa é DUPLA:\n"
        "1. SEGMENTAR o texto bruto em referências bibliográficas individuais.\n"
        "2. ESTRUTURAR os campos de cada referência segmentada.\n\n"
        "REGRAS DE SEGMENTAÇÃO:\n"
        "- Cada referência geralmente começa com o nome do autor em caixa alta (ex: 'SILVA, J.') "
        "ou numeração (ex: '[1]', '1.').\n"
        "- Referências que começam com '__' indicam repetição do autor da referência anterior "
        "- segmente normalmente, mas copie o campo 'authors' da referência anterior.\n"
        "- Junte linhas quebradas de uma mesma referência (uma referência pode ocupar múltiplas linhas).\n"
        "- Preserve o texto original de cada referência no campo 'raw_text'.\n\n"
        "REGRAS IMPORTANTES SOBRE OS AUTORES:\n"
        "- Algumas referências começam com '__' (ex: '__, A. C. Some title...'). Isto significa que os autores são OS MESMOS da referência anterior.\n"
        "- Ao processar uma referência com '__', copie o campo 'authors' da referência imediatamente anterior.\n"
        "- Para referências com múltiplos autores, SEPARA cada autor individualmente na lista.\n"
        "- Formato de cada autor: 'SOBRENOME, Prenome' ou 'SOBRENOME, P. C.' (caixa alta no sobrenome).\n"
        "- Podem ter casos em que os autores são separados por vírgula (,) ao invés de ponto e vírgula (;).\n"
        "- Exemplos de separação:\n"
        "  * SILVA, J. P.; SANTOS, M. → [\"SILVA, J. P.\", \"SANTOS, M.\"]\n"
        "  * SOUZA, A., LIMA, B., OLIVEIRA, C. → [\"SOUZA, A.\", \"LIMA, B.\", \"OLIVEIRA, C.\"]\n"
        "  * ALMEIDA, A. e COSTA, B. → [\"ALMEIDA, A.\", \"COSTA, B.\"]\n"
        "- Se houver apenas um autor, retorne uma lista com um elemento.\n"
        "- Se não conseguir identificar múltiplos autores claramente, retorne como um único autor na lista.\n\n"
        "CAMPOS A EXTRAIR POR REFERÊNCIA:\n"
        "- raw_text: O texto bruto original da referência segmentada (preservado tal qual).\n"
        "- authors: Lista de autores em caixa alta, na ordem que aparecem. Formato: [\"SOBRENOME, Prenome\", ...].\n"
        "- title: O título principal da obra citada.\n"
        "- year: O ano de publicação (inteiro). Se não houver, use null.\n"
        "- type: Classificação ('Artigo de Periódico', 'Livro', 'Capítulo de Livro', 'Dissertação/Tese', 'Trabalho em Congresso/Anais', 'Outros').\n"
        "- university: Se for dissertação ou tese, a universidade mencionada. Se não, null.\n\n"
        "REGRAS DE RETORNO:\n"
        "1. Preencha o esquema JSON de saída fornecido, mapeando todas as referências no campo 'references'.\n"
        "2. Não invente informações. Se o campo for ausente, retorne null.\n"
        "3. Preserve a ordem de leitura do texto.\n\n"
        f"TEXTO BRUTO DAS REFERÊNCIAS:\n{raw_references_text}"
    )
    return prompt


def pdf_pages_to_images(pdf_path: str, page_indices: list, dpi: int = 72) -> list:
    """
    Converte páginas específicas de um PDF para imagens JPEG em base64.
    Retorna lista de {"page_num": int, "base64": str}.
    """
    images = []
    try:
        pdf_bytes = get_pdf_bytes(pdf_path)
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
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
    file_path = AIHandler.get_batch_temp_path(filename)
    with open(file_path, "w", encoding="utf-8") as f:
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

    return str(file_path)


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

        db_job = crud.create_batch_job(
            db,
            job_type="vision_fallback",
            openai_batch_id=batch_job.id,
            model_used=MODEL_CITATION_PARSER,
            request_count_total=len(data_list),
            batch_file_path=AIHandler.get_submitted_batch_reference(file_path),
        )
        AIHandler.cleanup_batch_file(file_path)

        return {
            "status": "success",
            "message": "Job de fallback vision enviado.",
            "batch_id": batch_job.id,
            "batch_job_id": db_job.id,
            "submitted_count": len(data_list),
            "skipped_count": skipped_count,
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Falha ao iniciar fallback vision: {str(e)}",
        }


def collect_vision_fallback_pipeline(
    db: Session, batch_id: Optional[str] = None, batch_job_id: Optional[int] = None
) -> dict:
    """
    Coleta os resultados do fallback vision, insere CitedReference direto
    (sem re-leitura do PDF, pois as citações já vêm do LLM).
    """
    if not batch_id and batch_job_id:
        job_row = (
            db.query(models.BatchJob).filter(models.BatchJob.id == batch_job_id).first()
        )
        if job_row:
            batch_id = job_row.openai_batch_id

    if not batch_id:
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
        total_references_reused = 0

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

                existing = find_cited_reference_by_raw_text(db, ref_text)
                if existing:
                    link_publication_to_cited_reference(db, pub_id, existing.id)
                    total_references_reused += 1
                    continue

                new_ref = models.CitedReference(
                    publication_id=pub_id,
                    raw_text=ref_text.strip(),
                    raw_text_hash=raw_text_hash(ref_text),
                )
                db.add(new_ref)
                db.flush()
                link_publication_to_cited_reference(db, pub_id, new_ref.id)
                total_references_inserted += 1

            log = models.ReferenceExtractionLog(
                publication_id=pub_id, status="SUCCESS", error_message=None
            )
            db.add(log)
            success_count += 1

        db.commit()
        if batch_job_id:
            crud.update_batch_job_status(db, batch_job_id, "collected")
        return {
            "status": "success",
            "message": f"Fallback vision concluído: {success_count} PDFs processados. {total_references_inserted} referências inseridas, {total_references_reused} reaproveitadas.",
        }
    except Exception as e:
        db.rollback()
        if batch_job_id:
            crud.update_batch_job_status(
                db, batch_job_id, "failed", error_message=str(e)
            )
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
    file_path = AIHandler.get_batch_temp_path(filename)
    with open(file_path, "w", encoding="utf-8") as f:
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

    return str(file_path)


def create_citation_parser_batch_file(
    data_list: list, filename: str = "batch_citation_parser.jsonl"
) -> str:
    """
    Cria o arquivo JSONL para a fase 2 (gpt-5.4-mini).
    data_list: [{"publication_id": int, "page_start": int, "page_end": int, "raw_references_text": str}]
    """
    file_path = AIHandler.get_batch_temp_path(filename)
    with open(file_path, "w", encoding="utf-8") as f:
        for item in data_list:
            pub_id = item["publication_id"]
            page_start = item["page_start"]
            prompt = build_citation_extraction_prompt(item["raw_references_text"])

            request = {
                "custom_id": f"citparse_{pub_id}_p{page_start}",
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
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "citation_extraction",
                            "strict": True,
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "references": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "raw_text": {"type": ["string", "null"]},
                                                "authors": {
                                                    "type": "array",
                                                    "items": {"type": "string"},
                                                },
                                                "title": {"type": ["string", "null"]},
                                                "year": {"type": ["integer", "null"]},
                                                "type": {"type": ["string", "null"]},
                                                "university": {"type": ["string", "null"]},
                                            },
                                            "required": [
                                                "raw_text",
                                                "authors",
                                                "title",
                                                "year",
                                                "type",
                                                "university",
                                            ],
                                            "additionalProperties": False,
                                        },
                                    }
                                },
                                "required": ["references"],
                                "additionalProperties": False,
                            },
                        },
                    },
                    "temperature": 0.0,
                },
            }
            f.write(json.dumps(request, ensure_ascii=False) + "\n")

    return str(file_path)


def resolve_author_entity(db: Session, raw_author: str) -> tuple:
    """
    Resolve uma citação para um CanonicalAuthor existente ou cria um novo.
    Retorna: (canonical_author_id, validation_needed_flag)

    Política de resolução (docs/WIP_CONFLICTS_OPTIMIZATION.md, Etapa 1):
    - match em AuthorAlias para todos os formatos, inclusive abreviados, com
      exatamente um alvo: automático (validation_need=False). O alias é decisão
      explícita da curadoria e vence o autor canônico provisório órfão;
    - match exato em CanonicalAuthor: automático;
    - abreviação sem alias: sempre pendente (validation_need=True),
      independentemente da quantidade de candidatos locais;
    - alias inconsistente (mesmo alias_name em autores distintos, legado):
      pendência segura, nunca escolhe um alvo silenciosamente;
    - o pipeline nunca cria aliases; apenas a curadoria os cria.
    """
    if not raw_author or not raw_author.strip():
        return None, False

    cleaned_name = raw_author.strip().upper()

    # 1. Verifica correspondência em Aliases
    # Aliases valem para todos os formatos de nome, inclusive abreviados, e
    # vencem o match exato: um alias é decisão explícita da curadoria, enquanto
    # um canônico com o mesmo nome pode ser provisório órfão. Aceita apenas se
    # houver exatamente um alvo; aliases inconsistentes (mesmo alias_name em
    # autores distintos) nunca caem em `.first()` e retornam pendência segura.
    alias_targets = (
        db.query(models.AuthorAlias.canonical_author_id)
        .filter(models.AuthorAlias.alias_name == cleaned_name)
        .distinct()
        .all()
    )
    if len(alias_targets) == 1:
        return alias_targets[0][0], False
    if len(alias_targets) > 1:
        return alias_targets[0][0], True

    # 2. Verifica correspondência exata de nome canônico
    exact_canonical = (
        db.query(models.CanonicalAuthor)
        .filter(models.CanonicalAuthor.canonical_name == cleaned_name)
        .first()
    )
    if exact_canonical:
        return exact_canonical.id, False

    # 3. Lógica de detecção de ambiguidade (iniciais de prenome)
    # Ex: CONTI, A. ou CONTI, A. C. ou CONTI, A. C. M.
    match = re.match(r"^([A-Z\-\s]+),\s+([A-Z](?:\.\s*[A-Z])*\.?)$", cleaned_name)
    if match:
        surname = match.group(1).strip()
        initial = match.group(2)

        # Procura autores canônicos com o mesmo sobrenome e cuja primeira letra do prenome bata
        candidates = (
            db.query(models.CanonicalAuthor)
            .filter(models.CanonicalAuthor.canonical_name.like(f"{surname}%,%"))
            .all()
        )
        matching_candidates = []
        for c in candidates:
            c_upper = c.canonical_name.upper()
            c_match = re.match(r"^([A-Z\-\s]+),\s+([A-Z])", c_upper)
            if c_match:
                c_surname = c_match.group(1).strip()
                c_initial = c_match.group(2)
                input_first_initial = initial[0]
                if c_surname == surname and c_initial == input_first_initial:
                    matching_candidates.append(c)

        if len(matching_candidates) > 1:
            # Conflito de ambiguidade detectado (ex: CONTI, Alana e CONTI, Amanda)
            chosen = matching_candidates[0]
            return chosen.id, True
        elif len(matching_candidates) == 1:
            # Apenas um candidato correspondente — resolve direto (sem criar alias)
            chosen = matching_candidates[0]
            # Nomes abreviados sempre retornam ambiguidade=True
            return chosen.id, is_abbreviated_name(cleaned_name)

    # 4. Caso contrário, cria um novo autor canônico (alias será criado apenas pela curadoria).
    # O flush disponibiliza o ID sem confirmar a transação externa da coleta.
    new_author = models.CanonicalAuthor(canonical_name=cleaned_name)
    db.add(new_author)
    db.flush()
    return new_author.id, False


def resolve_authors_entities(
    db: Session, raw_authors: list
) -> tuple:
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
        if not raw_author or not raw_author.strip():
            continue
        author_id, is_ambiguous = resolve_author_entity(db, raw_author)
        if author_id:
            resolved_ids.append(author_id)
            validation_needs.append(1 if is_ambiguous else 0)

    return resolved_ids, validation_needs


def is_abbreviated_name(name: str) -> bool:
    """
    Verifica se o nome contém apenas iniciais (abreviado).
    Exemplos: "CONTI, A." → True, "CONTI, A. C." → True,
              "CONTI, Alana" → False, "CONTI, Alana Clara" → False
    """
    if not name or "," not in name:
        return False

    parts = name.split(",", 1)
    if len(parts) < 2:
        return False

    prenome = parts[1].strip()
    # Tem ponto → abreviado (A., A. C., A.C.M.)
    # Sem ponto e cada palavra tem 1 letra → abreviado (A, B, A B)
    # Sem ponto e qualquer palavra tem >1 letra → nome completo
    has_dot = "." in prenome
    words = prenome.split()
    all_single = all(len(w.rstrip(".")) == 1 for w in words)
    return has_dot or all_single


def normalize_title(title: str) -> str:
    if not title:
        return ""
    t = title.lower().strip()
    t = re.sub(r"[^\w\s]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t


def find_cited_reference_by_raw_text(db: Session, raw_text: str):
    """Busca a referência canônica pelo texto bruto normalizado.

    O hash reduz a busca para poucas linhas. A comparação final pelo texto
    normalizado protege contra uma colisão de hash e também permite reutilizar
    registros legados cujo hash ainda não foi preenchido.
    """
    normalized_raw_text = normalize_raw_text(raw_text)
    if not normalized_raw_text:
        return None

    reference_hash = raw_text_hash(raw_text)
    candidates = (
        db.query(models.CitedReference)
        .filter(models.CitedReference.raw_text_hash == reference_hash)
        .order_by(models.CitedReference.id)
        .all()
    )
    for candidate in candidates:
        if normalize_raw_text(candidate.raw_text) == normalized_raw_text:
            return candidate

    # Compatibilidade com bancos que ainda não receberam o backfill. Ao encontrar
    # uma linha legada equivalente, preenche o hash na mesma transação corrente.
    legacy_candidates = (
        db.query(models.CitedReference)
        .filter(
            (models.CitedReference.raw_text_hash.is_(None))
            | (models.CitedReference.raw_text_hash == "")
        )
        .order_by(models.CitedReference.id)
        .all()
    )
    for candidate in legacy_candidates:
        if normalize_raw_text(candidate.raw_text) == normalized_raw_text:
            candidate.raw_text_hash = reference_hash
            return candidate

    return None


def find_similar_cited_reference(
    db: Session, author_ids: list, parsed_title: str, parsed_year: int
):
    """
    Busca referência similar para deduplicação.
    Estratégia:
    1. Título normalizado + ano: retorna imediatamente (dedup automático)
    2. Apenas autores (2+): busca por conjunto de autores + ano
    3. Fallback: retorna None
    """
    if not parsed_title and not author_ids:
        return None

    # Estratégia 1: Título + ano (dedup automático, sem verificar autores)
    if parsed_title and parsed_year:
        normalized = normalize_title(parsed_title)
        candidates = (
            db.query(models.CitedReference)
            .filter(
                models.CitedReference.parsed_title.isnot(None),
                models.CitedReference.parsed_year == parsed_year,
            )
            .all()
        )
        for c in candidates:
            if normalize_title(c.parsed_title) == normalized:
                return c

    # Estratégia 2: Apenas autores (menos restritivo, fallback)
    if author_ids and len(author_ids) >= 2:
        for ref in db.query(models.CitedReference).all():
            ref_author_ids = {a.id for a in ref.authors}
            if set(author_ids) == ref_author_ids:
                if parsed_year and ref.parsed_year == parsed_year:
                    return ref
                if not parsed_year and not ref.parsed_year:
                    return ref

    return None


def link_publication_to_cited_reference(db: Session, pub_id: int, ref_id: int) -> bool:
    """
    Cria o vínculo N:M apenas quando ele ainda não existe.

    A verificação explícita evita trabalho duplicado e a chave primária composta da
    tabela associativa continua sendo a garantia contra concorrência.
    """
    link_exists = db.execute(
        select(models.publication_cited_references.c.cited_reference_id).where(
            models.publication_cited_references.c.publication_id == pub_id,
            models.publication_cited_references.c.cited_reference_id == ref_id,
        )
    ).first()
    if link_exists:
        return False

    db.execute(
        models.publication_cited_references.insert().values(
            publication_id=pub_id,
            cited_reference_id=ref_id,
        )
    )
    return True


def collect_citation_detection_results(
    db: Session,
    text_batch_id: Optional[str] = None,
    vision_batch_id: Optional[str] = None,
    batch_job_id: Optional[int] = None,
) -> dict:
    """
    Coleta consolidada da Fase 1: resultados do pipeline de texto E do fallback vision.
    Retorna um único resposta com os dois resultados.
    """
    text_batch_job_id = None
    vision_batch_job_id = None

    if not batch_job_id and not text_batch_id and not vision_batch_id:
        # Fallback: Encontra o último batch job de detecção de páginas
        job_row = (
            db.query(models.BatchJob)
            .filter(models.BatchJob.job_type == "page_detection")
            .order_by(models.BatchJob.id.desc())
            .first()
        )
        if job_row:
            text_batch_id = job_row.openai_batch_id
            text_batch_job_id = job_row.id
        
        # Encontra o último batch job de vision_fallback
        vision_row = (
            db.query(models.BatchJob)
            .filter(models.BatchJob.job_type == "vision_fallback")
            .order_by(models.BatchJob.id.desc())
            .first()
        )
        if vision_row:
            vision_batch_id = vision_row.openai_batch_id
            vision_batch_job_id = vision_row.id

    elif batch_job_id and not text_batch_id and not vision_batch_id:
        job_row = (
            db.query(models.BatchJob).filter(models.BatchJob.id == batch_job_id).first()
        )
        if job_row:
            if job_row.job_type == "page_detection":
                text_batch_id = job_row.openai_batch_id
                text_batch_job_id = batch_job_id
            elif job_row.job_type == "vision_fallback":
                vision_batch_id = job_row.openai_batch_id
                vision_batch_job_id = batch_job_id

    text_result = None
    if text_batch_id:
        text_result = collect_page_detection_pipeline(
            db, batch_id=text_batch_id, batch_job_id=text_batch_job_id
        )

    vision_result = None
    if vision_batch_id:
        vision_result = collect_vision_fallback_pipeline(
            db, batch_id=vision_batch_id, batch_job_id=vision_batch_job_id
        )

    # 3. Consolidação
    statuses = []
    if text_result:
        statuses.append(text_result.get("status"))
    if vision_result:
        statuses.append(vision_result.get("status"))

    if not statuses:
        return {
            "status": "error",
            "message": "Nenhum lote ativo ou completado de detecção de páginas ou vision fallback encontrado para coleta.",
        }

    if "error" in statuses:
        consolidated_status = "error"
    elif "success" in statuses:
        consolidated_status = "success"
    else:
        consolidated_status = "info"

    messages = []
    if text_result and text_result.get("message"):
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
    Busca publicações que tenham caminho_local/URL preenchidos e não tenham log de extração bem-sucedida ou ativa.
    """
    # Publicações com PDFs baixados e sem log concluído ou ativo
    logs_subquery = db.query(models.ReferenceExtractionLog.publication_id)
    query = db.query(models.Publication).filter(
        models.Publication.caminho_local.isnot(None),
        models.Publication.caminho_local != "",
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
                    pdf_bytes_check = get_pdf_bytes(pdf_path)
                    with pdfplumber.open(io.BytesIO(pdf_bytes_check)) as pdf_check:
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

    # Aciona fallback vision para PDFs escaneados (Temporariamente suspenso, apenas registrando no log)
    vision_result = None
    if vision_candidates:
        for candidate in vision_candidates:
            pub_id = candidate["publication_id"]
            log = models.ReferenceExtractionLog(
                publication_id=pub_id,
                status="PENDING_VISION_FALLBACK",
                error_message="Identificado para fallback vision (PDF escaneado/imagem). Envio OpenAI temporariamente suspenso.",
            )
            db.add(log)
        db.commit()
        vision_result = {
            "status": "info",
            "message": f"{len(vision_candidates)} PDFs registrados para fallback vision futuro (envio OpenAI suspenso).",
        }

    if not data_list:
        result_msg = f"{skipped_count} publicações processadas."
        if vision_result:
            result_msg += f" Fallback vision: {vision_result.get('message', '')}"
        return {
            "status": "info",
            "message": result_msg,
            "vision_fallback": vision_result,
        }

    # Inicializa o AIHandler e dispara o job de Batch na OpenAI
    ai = AIHandler()
    if not ai.client:
        return {
            "status": "error",
            "message": "Cliente OpenAI não configurado. Verifique o .env.",
        }

    # Salva o arquivo de lote JSONL somente quando o cliente OpenAI está disponível.
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"batch_pagedetect_{timestamp}.jsonl"
    file_path = create_page_detection_batch_file(data_list, filename=filename)

    try:
        # Faz upload e inicia o Batch Job no endpoint de Chat
        with open(file_path, "rb") as f:
            openai_file = ai.client.files.create(file=f, purpose="batch")

        batch_job = ai.client.batches.create(
            input_file_id=openai_file.id,
            endpoint="/v1/chat/completions",
            completion_window="24h",
        )

        db_job = crud.create_batch_job(
            db,
            job_type="page_detection",
            openai_batch_id=batch_job.id,
            model_used=MODEL_PAGE_DETECTOR,
            request_count_total=len(data_list),
            batch_file_path=AIHandler.get_submitted_batch_reference(file_path),
        )
        AIHandler.cleanup_batch_file(file_path)

        return {
            "status": "success",
            "message": "Job de lote para detecção de páginas de referências enviado.",
            "batch_id": batch_job.id,
            "batch_job_id": db_job.id,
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
    db: Session, batch_id: Optional[str] = None, batch_job_id: Optional[int] = None
) -> dict:
    """
    Coleta os resultados da Fase 1, salva a faixa de páginas detectada na Publication
    e atualiza seu status para REFERENCES_PARSING (pronto para a Fase 2).
    """
    if not batch_id and batch_job_id:
        job_row = (
            db.query(models.BatchJob).filter(models.BatchJob.id == batch_job_id).first()
        )
        if job_row:
            batch_id = job_row.openai_batch_id

    if not batch_id:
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
        results_jsonl = ai.get_batch_results(job.output_file_id)

        success_count = 0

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
            if not pub or not pub.caminho_local:
                continue

            pub.pagina_inicio_ref = start_p
            pub.pagina_fim_ref = end_p
            pub.status = "REFERENCES_PARSING"

            log = models.ReferenceExtractionLog(
                publication_id=pub_id, status="SUCCESS", error_message=None
            )
            db.add(log)
            success_count += 1

        db.commit()
        if batch_job_id:
            crud.update_batch_job_status(db, batch_job_id, "collected")
        return {
            "status": "success",
            "message": f"Fase 1 concluída com sucesso para {success_count} PDFs.",
        }
    except Exception as e:
        db.rollback()
        if batch_job_id:
            crud.update_batch_job_status(
                db, batch_job_id, "failed", error_message=str(e)
            )
        return {
            "status": "error",
            "message": f"Erro grave ao processar resultados da Fase 1: {str(e)}",
        }


PAGES_PER_BATCH = 4


def start_citation_parsing_pipeline(db: Session) -> dict:
    """
    Inicia a Fase 2: para cada publicação com status REFERENCES_PARSING,
    lê o PDF nas páginas identificadas e cria batch items de 4 páginas cada.
    A LLM segmenta + estrutura as referências numa única passada.
    """
    active_job = (
        db.query(models.BatchJob)
        .filter(
            models.BatchJob.job_type == "citation_parsing",
            models.BatchJob.status.in_(("in_progress", "completed", "collecting")),
        )
        .order_by(models.BatchJob.id.desc())
        .first()
    )
    if active_job:
        return {
            "status": "info",
            "message": (
                "Já existe um job de Fase 2 pendente de coleta "
                f"(ID {active_job.id}, status '{active_job.status}')."
            ),
            "batch_job_id": active_job.id,
        }

    pending_pubs = (
        db.query(models.Publication)
        .filter(
            models.Publication.status == "REFERENCES_PARSING",
            models.Publication.pagina_inicio_ref.isnot(None),
            models.Publication.pagina_fim_ref.isnot(None),
            models.Publication.caminho_local.isnot(None),
            models.Publication.caminho_local != "",
        )
        .all()
    )

    if not pending_pubs:
        return {
            "status": "info",
            "message": "Nenhuma publicação com status 'REFERENCES_PARSING' no banco de dados.",
        }

    data_list = []
    skipped_count = 0

    for pub in pending_pubs:
        try:
            pdf_bytes = get_pdf_bytes(pub.caminho_local)
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                total_pdf_pages = len(pdf.pages)
                start_p = max(0, min(pub.pagina_inicio_ref - 1, total_pdf_pages - 1))
                end_p = max(0, min(pub.pagina_fim_ref - 1, total_pdf_pages - 1))
                ref_page_count = end_p - start_p + 1

                num_batches = ceil(ref_page_count / PAGES_PER_BATCH)

                for i in range(num_batches):
                    page_start = start_p + (i * PAGES_PER_BATCH)
                    page_end = min(page_start + PAGES_PER_BATCH - 1, end_p)

                    full_text = ""
                    for idx in range(page_start, page_end + 1):
                        raw_text = pdf.pages[idx].extract_text() or ""
                        cleaned_text = re.sub(
                            r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", raw_text
                        )
                        full_text += cleaned_text + "\n"

                    if not full_text.strip():
                        continue

                    data_list.append(
                        {
                            "publication_id": pub.id,
                            "page_start": page_start + 1,
                            "page_end": page_end + 1,
                            "raw_references_text": full_text,
                        }
                    )
        except Exception as e:
            log = models.ReferenceExtractionLog(
                publication_id=pub.id,
                status="FAILED_PARSING",
                error_message=f"Erro ao ler PDF para Fase 2: {str(e)}",
            )
            db.add(log)
            skipped_count += 1

    db.commit()

    if not data_list:
        return {
            "status": "info",
            "message": f"Nenhum batch item gerado. {skipped_count} publicações com falha.",
        }

    ai = AIHandler()
    if not ai.client:
        return {"status": "error", "message": "Cliente OpenAI não configurado."}

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"batch_citparse_{timestamp}.jsonl"
    file_path = create_citation_parser_batch_file(data_list, filename=filename)

    try:
        with open(file_path, "rb") as f:
            openai_file = ai.client.files.create(file=f, purpose="batch")

        batch_job = ai.client.batches.create(
            input_file_id=openai_file.id,
            endpoint="/v1/chat/completions",
            completion_window="24h",
        )

        db_job = crud.create_batch_job(
            db,
            job_type="citation_parsing",
            openai_batch_id=batch_job.id,
            model_used=MODEL_CITATION_PARSER,
            request_count_total=len(data_list),
            batch_file_path=AIHandler.get_submitted_batch_reference(file_path),
        )
        AIHandler.cleanup_batch_file(file_path)

        return {
            "status": "success",
            "message": "Job de lote para estruturação de citações enviado.",
            "batch_id": batch_job.id,
            "batch_job_id": db_job.id,
            "submitted_blocks": len(data_list),
            "skipped_count": skipped_count,
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Falha ao iniciar o processamento em lote da OpenAI: {str(e)}",
        }


def collect_citation_parsing_pipeline(
    db: Session, batch_job_id: Optional[int] = None
) -> dict:
    """
    Coleta os resultados da Fase 2, cria CitedReference individuais já estruturados,
    resolve autores canônicos e atualiza Publication.status = REFERENCES_COMPLETED.
    """
    if not batch_job_id:
        return {
            "status": "error",
            "message": "batch_job_id é obrigatório para coletar a Fase 2.",
        }

    job_row = (
        db.query(models.BatchJob).filter(models.BatchJob.id == batch_job_id).first()
    )
    if not job_row or job_row.job_type != "citation_parsing":
        return {"status": "error", "message": "Job de Fase 2 não encontrado."}

    if job_row.status == "collected":
        return {
            "status": "info",
            "message": "Este job de Fase 2 já foi coletado.",
        }

    if job_row.status != "completed":
        return {
            "status": "info",
            "message": f"O job de Fase 2 está em status: {job_row.status}.",
        }

    batch_id = job_row.openai_batch_id
    # A consulta acima abre uma transação somente de leitura. Fecha-a antes de
    # buscar a resposta OpenAI e de iniciar a transação exclusiva de importação.
    db.rollback()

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

        # SQLite usa um lock de escrita exclusivo durante a importação. Assim,
        # uma segunda coleta espera a primeira terminar e falha ao reivindicar o job.
        db.execute(text("BEGIN IMMEDIATE"))
        claim = db.execute(
            update(models.BatchJob)
            .where(
                models.BatchJob.id == batch_job_id,
                models.BatchJob.job_type == "citation_parsing",
                models.BatchJob.status == "completed",
            )
            .values(status="collecting", error_message=None)
        )
        if claim.rowcount != 1:
            db.rollback()
            current_job = (
                db.query(models.BatchJob)
                .filter(models.BatchJob.id == batch_job_id)
                .first()
            )
            current_status = current_job.status if current_job else "desconhecido"
            return {
                "status": "info",
                "message": f"O job de Fase 2 não pode ser coletado (status: {current_status}).",
            }

        success_count = 0
        reused_count = 0
        ambiguity_count = 0
        pub_ids_processed = set()

        for line in results_jsonl:
            if not line.strip():
                continue

            res = json.loads(line)
            custom_id = res.get("custom_id")
            if not custom_id or "response" not in res:
                raise ValueError("Resultado de citação sem custom_id ou response.")

            parts = custom_id.split("_")
            if len(parts) < 2 or parts[0] != "citparse":
                raise ValueError(f"custom_id inválido para Fase 2: {custom_id}")
            pub_id = int(parts[1])

            response_body = res["response"].get("body", {})
            message_content = response_body["choices"][0]["message"]["content"]
            block_dict = json.loads(message_content)
            structured_block = block_dict.get("references")
            if not isinstance(structured_block, list):
                raise ValueError(f"Resposta de citações inválida para pub {pub_id}.")

            for item in structured_block:
                if not isinstance(item, dict):
                    raise ValueError(f"Item de citação inválido para pub {pub_id}.")

                raw_text = item.get("raw_text", "")
                if not raw_text or len(raw_text.strip()) < 15:
                    continue

                existing_by_raw_text = find_cited_reference_by_raw_text(db, raw_text)
                if existing_by_raw_text:
                    link_publication_to_cited_reference(
                        db, pub_id, existing_by_raw_text.id
                    )
                    reused_count += 1
                    continue

                raw_authors = item.get("authors", [])
                author_ids, validation_needs = resolve_authors_entities(db, raw_authors)

                existing = find_similar_cited_reference(
                    db, author_ids, item.get("title"), item.get("year")
                )

                if existing:
                    link_publication_to_cited_reference(db, pub_id, existing.id)
                    reused_count += 1
                    continue

                if any(vn == 1 for vn in validation_needs):
                    ambiguity_count += 1

                new_ref = models.CitedReference(
                    publication_id=pub_id,
                    raw_text=raw_text.strip(),
                    raw_text_hash=raw_text_hash(raw_text),
                    parsed_title=item.get("title"),
                    parsed_year=item.get("year"),
                    publication_type=item.get("type", "Outros"),
                    university=item.get("university"),
                )
                db.add(new_ref)
                db.flush()

                # Deduplica author_ids, mantendo validation_need mais baixo (0 = aprovado)
                seen_authors: dict[int, int] = {}
                for author_id, val_need in zip(author_ids, validation_needs):
                    if author_id not in seen_authors or val_need < seen_authors[author_id]:
                        seen_authors[author_id] = val_need
                unique_authors = list(seen_authors.items())

                # Adiciona autores via tabela associativa (com validation_need individual)
                for idx, (author_id, val_need) in enumerate(unique_authors):
                    db.execute(
                        models.cited_reference_authors.insert().values(
                            cited_reference_id=new_ref.id,
                            canonical_author_id=author_id,
                            ordem=idx + 1,
                            validation_need=val_need,
                        )
                    )

                link_publication_to_cited_reference(db, pub_id, new_ref.id)
                success_count += 1

            pub_ids_processed.add(pub_id)

        for pub_id in pub_ids_processed:
            pub = (
                db.query(models.Publication)
                .filter(models.Publication.id == pub_id)
                .first()
            )
            if pub:
                pub.status = "REFERENCES_COMPLETED"

        db.query(models.BatchJob).filter(models.BatchJob.id == batch_job_id).update(
            {
                "status": "collected",
                "completed_at": datetime.utcnow(),
                "error_message": None,
            }
        )
        db.commit()
        return {
            "status": "success",
            "message": f"Processamento concluído. {success_count} citações novas, {reused_count} reaproveitadas. {ambiguity_count} ambiguidades detectadas.",
        }
    except Exception as e:
        db.rollback()
        # Como a reivindicação do job faz parte da mesma transação, o rollback
        # mantém seu status anterior ('completed') e permite uma nova tentativa.
        return {"status": "error", "message": f"Erro grave ao coletar Fase 2: {str(e)}"}
