import json

from backend.config import (
    RAW_DIR,
    PROCESSED_DIR,
    CORPUS_MANIFEST
)

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement
)

from backend.ingestion.pdf_loader import (
    PDFLoader
)

from backend.ingestion.quality_validator import (
    QualityValidator
)

from backend.services.storage_service import (
    StorageService
)


def main():

    print("=" * 60)
    print("MAINTIDOC - TEST STORAGE SERVICE")
    print("=" * 60)

    # 1. Charger le manifeste

    with CORPUS_MANIFEST.open(
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    metadata = DocumentMetadata.model_validate(
        manifest["documents"][0]
    )

    # 2. Recuperer le PDF

    pdf_path = RAW_DIR / metadata.filename

    loader = PDFLoader(pdf_path)

    with loader.load() as document:

        total_pages = document.page_count

        is_repaired = document.is_repaired

    # 3. Charger les elements extraits

    output_directory = (

        PROCESSED_DIR /

        metadata.document_id /

        metadata.revision
    )

    filenames = [

        "text_elements.json",

        "table_elements.json",

        "image_elements.json",

        "page_elements.json"
    ]

    all_elements = []

    for filename in filenames:

        with (output_directory / filename).open(
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

        elements = [

            ExtractedElement.model_validate(item)

            for item in data
        ]

        all_elements.extend(elements)

        print(
            f"[OK] {filename} : "
            f"{len(elements)} elements"
        )

    # 4. Controle de qualite

    validator = QualityValidator(metadata)

    report = validator.validate_document(

        elements=all_elements,

        total_pages=total_pages,

        is_repaired=is_repaired
    )

    if not report.is_valid:

        raise RuntimeError(report.errors)

    print("[OK] Controle de qualite")

    # 5. Initialiser le service

    storage_service = StorageService(metadata)

    try:

        # 6. Transferer le PDF original

        original_key = storage_service.upload_original(
            pdf_path
        )

        print("\nPDF original :", original_key)

        # 7. Transferer les elements

        uploaded_elements = (
            storage_service.upload_elements(
                all_elements
            )
        )

        # 8. Transferer le rapport de qualite

        quality_key = (
            storage_service.upload_json_report(

                filename="quality_report.json",

                data=report.to_dict()
            )
        )

        # 9. Transferer les metadonnees

        elements_key = (
            storage_service.upload_json_report(

                filename="ingestion_elements.json",

                data=[

                    element.model_dump(mode="json")

                    for element in uploaded_elements
                ]
            )
        )

        # 10. Verifier le nombre d'objets

        statistics = (
            storage_service.get_upload_statistics()
        )

        expected_objects = (

            1

            + report.total_tables * 2

            + report.total_images

            + report.total_rendered_pages

            + 2
        )

        if (
            statistics["total_uploaded_objects"]
            != expected_objects
        ):

            raise RuntimeError(
                "Nombre d'objets transfere incorrect."
            )

        print("\n--- STATISTIQUES ---")

        print(
            json.dumps(
                statistics,
                indent=4,
                ensure_ascii=False
            )
        )

        print("\nRapport qualite :", quality_key)

        print("Metadonnees :", elements_key)

        print("\n[OK] Tous les fichiers ont ete verifies")

    finally:

        # Nettoyer uniquement les objets de ce test

        storage_service.cleanup_uploaded_objects()

    print("\n[OK] Test Storage Service termine")


if __name__ == "__main__":

    main()