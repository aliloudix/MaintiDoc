import json

from collections import Counter

from backend.config import (
    OCR_DIR,
    PREPARED_DIR,
    CORPUS_MANIFEST
)

from backend.core.database import (
    SessionLocal
)

from backend.repositories.document_repository import (
    DocumentRepository
)

from backend.schemas.ingestion import (
    DocumentMetadata
)

from backend.preprocessing.text_cleaner import (
    TextCleaner
)

from backend.schemas.preprocessing import (
    OCRResult
)


def main():

    print("=" * 60)
    print("MAINTIDOC - TEXT CLEANING")
    print("=" * 60)

    cleaner = TextCleaner()

    with CORPUS_MANIFEST.open(
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    metadata = DocumentMetadata.model_validate(
        manifest["documents"][0]
    )

    prepared_texts = []

    # ==========================================
    # 1. TEXTES NATIFS DEPUIS POSTGRESQL
    # ==========================================

    with SessionLocal() as db:

        repository = DocumentRepository(db)

        document = repository.get_document(
            metadata.document_id,
            metadata.revision
        )

        if document is None:

            raise RuntimeError(
                "Document absent de PostgreSQL. "
                "Executer le pipeline d'ingestion."
            )

        if document.status != "completed":

            raise RuntimeError(
                "Ingestion non finalisee."
            )

        source_sha256 = document.sha256

        access_groups = list(
            document.access_groups
        )

        elements = repository.get_elements(
            document
        )

        for element in elements:

            if element.element_type != "text":

                continue

            result = cleaner.clean(
                element.content or ""
            )

            prepared_texts.append({

                "source_id": element.element_id,

                "document_id": document.document_id,

                "revision": document.revision,

                "page_number": element.page_number,

                "source_type": "native_text",

                "extraction_method": "pymupdf",

                "bbox": element.bbox,

                "access_groups": list(
                    element.access_groups
                ),

                "cleaning": result.model_dump(
                    mode="json"
                )
            })

    # ==========================================
    # 2. TEXTES OCR
    # ==========================================

    ocr_path = (

        OCR_DIR

        / metadata.document_id

        / metadata.revision

        / "ocr_results.json"
    )

    if not ocr_path.is_file():

        raise FileNotFoundError(
            f"Rapport OCR introuvable : {ocr_path}"
        )

    with ocr_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        ocr_report = json.load(file)

    if (
        ocr_report["document_id"]
        != metadata.document_id

        or ocr_report["revision"]
        != metadata.revision

        or ocr_report["source_sha256"]
        != source_sha256
    ):

        raise RuntimeError(
            "Le rapport OCR ne correspond pas "
            "au document ingere."
        )

    if set(ocr_report["access_groups"]) != set(
        access_groups
    ):

        raise RuntimeError(
            "Permissions OCR incoherentes."
        )

    if ocr_report["failed_regions"] > 0:

        raise RuntimeError(
            "Certaines regions OCR ont echoue."
        )

    for raw_result in ocr_report["results"]:

        ocr_result = OCRResult.model_validate(
            raw_result
        )

        if (
            ocr_result.document_id
            != metadata.document_id

            or ocr_result.revision
            != metadata.revision
        ):

            raise RuntimeError(
                "Resultat OCR incoherent."
            )

        if ocr_result.status != "completed":

            continue

        result = cleaner.clean(
            ocr_result.text
        )

        source_id = (

            f"{metadata.document_id}:"

            f"{metadata.revision}:"

            f"P{ocr_result.page_number:03d}:"

            f"OCR:{ocr_result.region_index:03d}"
        )

        prepared_texts.append({

            "source_id": source_id,

            "document_id": metadata.document_id,

            "revision": metadata.revision,

            "page_number": ocr_result.page_number,

            "source_type": "ocr_text",

            "extraction_method": "tesseract",

            "bbox": ocr_result.bbox,

            "average_confidence": (
                ocr_result.average_confidence
            ),

            "access_groups": access_groups,

            "cleaning": result.model_dump(
                mode="json"
            )
        })

    # ==========================================
    # 3. STATISTIQUES
    # ==========================================

    statistics = Counter(

        item["source_type"]

        for item in prepared_texts
    )

    original_characters = sum(

        item["cleaning"]["original_length"]

        for item in prepared_texts
    )

    cleaned_characters = sum(

        item["cleaning"]["cleaned_length"]

        for item in prepared_texts
    )

    modified_texts = sum(

        bool(item["cleaning"]["operations"])

        for item in prepared_texts
    )

    empty_texts = sum(

        item["cleaning"]["is_empty"]

        for item in prepared_texts
    )

    operations = Counter(

        operation

        for item in prepared_texts

        for operation in item["cleaning"]["operations"]
    )

    if not prepared_texts:

        raise RuntimeError(
            "Aucun texte disponible."
        )

    # ==========================================
    # 4. SAUVEGARDE
    # ==========================================

    report = {

        "document_id": metadata.document_id,

        "revision": metadata.revision,

        "source_sha256": source_sha256,

        "total_texts": len(prepared_texts),

        "native_texts": statistics["native_text"],

        "ocr_texts": statistics["ocr_text"],

        "modified_texts": modified_texts,

        "empty_texts": empty_texts,

        "original_characters": original_characters,

        "cleaned_characters": cleaned_characters,

        "operations": dict(operations),

        "texts": prepared_texts
    }

    output_directory = (

        PREPARED_DIR

        / metadata.document_id

        / metadata.revision
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (

        output_directory

        / "cleaned_texts.json"
    )

    with output_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nSTATISTIQUES")
    print("-" * 60)

    print("Textes natifs :", statistics["native_text"])

    print("Textes OCR :", statistics["ocr_text"])

    print("Total textes :", len(prepared_texts))

    print("Textes modifies :", modified_texts)

    print("Textes vides :", empty_texts)

    print("Caracteres avant :", original_characters)

    print("Caracteres apres :", cleaned_characters)

    print("\nOperations :", dict(operations))

    print("\nRapport :", output_path)

    print("\n[OK] Nettoyage termine")


if __name__ == "__main__":

    main()