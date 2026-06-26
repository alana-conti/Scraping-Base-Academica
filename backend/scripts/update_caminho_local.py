import sys
import os
import unicodedata
import re

sys.path.append(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

from backend.database.connection import SessionLocal
from backend.database import models

DOWNLOADS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "downloads_pdfs",
)


def strip_accents(text: str) -> str:
    """Remove acentos de uma string (NFD decomposition + filter)."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn")


def normalize_for_match(text: str) -> str:
    """Normaliza texto para comparação: sem acentos, só alfanuméricos+espaços, minúsculas."""
    text = strip_accents(text.lower())
    text = re.sub(r"[^a-z0-9\s]", " ", text)  # remove tudo que não é letra/digit/espaço
    text = re.sub(r"\s+", " ", text).strip()
    return text


def filename_to_title(filename: str) -> str:
    """Converte nome do arquivo (com underlines) em título para busca."""
    title = filename.rsplit(".", 1)[0]  # remove .pdf
    title = title.replace("_", " ")
    return title.strip()


def find_publication(db, title_candidate: str, title_normalized: str):
    """
    Busca publicação no DB com 3 estratégias:
      1. Match exato case-insensitive (titulo ILIKE)
      2. Match normalizado (sem acentos)
      3. Match parcial com LIKE (para truncados em 100 chars)
    Retorna a publicação encontrada ou None.
    """
    # 1) Match exato case-insensitive
    pub = (
        db.query(models.Publication)
        .filter(models.Publication.titulo.ilike(title_candidate))
        .first()
    )
    if pub:
        return pub

    # 2) Match normalizado (sem acentos) — busca todas as publicações sem caminho_local
    #    ou com caminho antigo do Google Drive, e compara em Python
    candidates = (
        db.query(models.Publication)
        .filter(models.Publication.titulo.isnot(None), models.Publication.titulo != "")
        .all()
    )

    for c in candidates:
        if normalize_for_match(c.titulo) == title_normalized:
            return c

    # 3) Match parcial — se o título candidato tem 100+ chars, tenta com LIKE
    if len(title_candidate) >= 95:
        partial = title_candidate[:90].strip()
        pub = (
            db.query(models.Publication)
            .filter(models.Publication.titulo.ilike(f"{partial}%"))
            .first()
        )
        if pub:
            return pub

    return None


def main():
    print("=" * 60)
    print("  Atualização de caminho_local das publicações")
    print(f"  Pasta de PDFs: {DOWNLOADS_DIR}")
    print("=" * 60)

    if not os.path.isdir(DOWNLOADS_DIR):
        print(f"ERRO: Diretório não encontrado: {DOWNLOADS_DIR}")
        return

    pdf_files = sorted(
        [f for f in os.listdir(DOWNLOADS_DIR) if f.lower().endswith(".pdf")]
    )
    print(f"\nPDFs encontrados na pasta: {len(pdf_files)}")

    db = SessionLocal()
    updated = 0
    matched = 0
    not_found = 0
    errors = 0
    not_found_files = []

    for filename in pdf_files:
        title_candidate = filename_to_title(filename)
        title_normalized = normalize_for_match(title_candidate)

        try:
            pub = find_publication(db, title_candidate, title_normalized)

            if not pub:
                not_found += 1
                not_found_files.append(filename)
                continue

            matched += 1
            new_path = os.path.abspath(os.path.join(DOWNLOADS_DIR, filename))

            if pub.caminho_local == new_path:
                continue

            pub.caminho_local = new_path
            db.commit()
            updated += 1

        except Exception as e:
            errors += 1
            print(f"  ERRO ao processar '{filename}': {e}")
            db.rollback()

    db.close()

    print(f"\n{'=' * 60}")
    print(f"  RESULTADO")
    print(f"{'=' * 60}")
    print(f"  PDFs processados:       {len(pdf_files)}")
    print(f"  Matches encontrados:    {matched}")
    print(f"  Atualizados com sucesso:{updated}")
    print(f"  Sem match no banco:     {not_found}")
    print(f"  Erros:                  {errors}")

    if not_found_files:
        print(f"\n--- Arquivos sem match ({len(not_found_files)}) ---")
        for f in not_found_files:
            print(f"  {f}")

    print(f"\nConcluído!")


if __name__ == "__main__":
    main()
