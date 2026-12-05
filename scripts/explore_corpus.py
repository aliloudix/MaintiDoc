import json
import hashlib
import re

import pymupdf

from backend.config import (
    RAW_DIR,
    CORPUS_MANIFEST,
    CORPUS_REPORT
)


def calculate_sha256(file_path):
    """Calculer l'empreinte numérique du document."""

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for block in iter(lambda: file.read(65536), b""):
            sha256.update(block)

    return sha256.hexdigest()


def explore_document(metadata):
    """Explorer les différentes modalités d'un PDF."""

    pdf_path = RAW_DIR / metadata["filename"]

    if not pdf_path.exists():
        raise FileNotFoundError(
            f"Document introuvable : {pdf_path}"
        )

    report = {
        "document_id": metadata["document_id"],
        "filename": metadata["filename"],
        "revision": metadata["revision"],
        "file_size_mb": round(
            pdf_path.stat().st_size / (1024 * 1024), 2
        ),
        "sha256": calculate_sha256(pdf_path),
        "total_pages": 0,
        "total_words": 0,
        "total_images": 0,
        "total_tables": 0,
        "table_detection_errors": [],
        "pages": []
    }

    with pymupdf.open(pdf_path) as document:

        report["total_pages"] = len(document)

        for page_number, page in enumerate(document, start=1):

            text = page.get_text("text")

            words = len(text.split())

            images = page.get_image_info()

            try:
                tables = page.find_tables().tables
                table_count = len(tables)

            except Exception as error:
                table_count = None

                report["table_detection_errors"].append({
                    "page": page_number,
                    "error": str(error)
                })

                print(
                    f"Erreur tableaux page {page_number}: {error}"
                )

            figure_ids = sorted(
                set(re.findall(r"\bFIG-\d+\b", text))
            )

            page_info = {
                "page_number": page_number,
                "word_count": words,
                "character_count": len(text),
                "image_count": len(images),
                "table_count": table_count,
                "figure_references": figure_ids,
                "ocr_candidate": len(text.strip()) < 50
            }

            report["pages"].append(page_info)

            report["total_words"] += words
            report["total_images"] += len(images)

            if table_count is not None:
                report["total_tables"] += table_count

            print(
                f"Page {page_number} | "
                f"Mots : {words} | "
                f"Images : {len(images)} | "
                f"Tableaux : {table_count}"
            )

    return report


def main():

    print("=" * 60)
    print("MAINTIDOC - EXPLORATION DU CORPUS")
    print("=" * 60)

    with open(
        CORPUS_MANIFEST,
        "r",
        encoding="utf-8"
    ) as file:
        manifest = json.load(file)

    corpus_report = {
        "corpus_name": manifest["corpus_name"],
        "documents": []
    }

    for metadata in manifest["documents"]:

        if metadata["status"] != "active":
            continue

        print(f"\nDocument : {metadata['filename']}")
        print("-" * 60)

        report = explore_document(metadata)

        corpus_report["documents"].append(report)

        print("\nRésumé du document")
        print("Pages :", report["total_pages"])
        print("Mots :", report["total_words"])
        print("Images :", report["total_images"])
        print("Tableaux détectés :", report["total_tables"])

    with open(
        CORPUS_REPORT,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            corpus_report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nRapport enregistré dans :")
    print(CORPUS_REPORT)


if __name__ == "__main__":
    main()