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


def main():

    print("=" * 60)
    print("MAINTIDOC - CONTROLE DE QUALITE")
    print("=" * 60)

    # 1. Charger le manifeste

    with CORPUS_MANIFEST.open(
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    document_metadata = DocumentMetadata.model_validate(
        manifest["documents"][0]
    )

    # 2. Charger le PDF

    loader = PDFLoader(
        RAW_DIR / document_metadata.filename
    )

    with loader.load() as document:

        total_pages = document.page_count

        is_repaired = document.is_repaired

    # 3. Recuperer les fichiers extraits

    output_directory = (
        PROCESSED_DIR /
        document_metadata.document_id /
        document_metadata.revision
    )

    filenames = [

        "text_elements.json",

        "table_elements.json",

        "image_elements.json",

        "page_elements.json"
    ]

    all_elements = []

    for filename in filenames:

        file_path = output_directory / filename

        if not file_path.is_file():

            raise FileNotFoundError(
                f"Fichier manquant : {file_path}"
            )

        with file_path.open(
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

    # 4. Validation du document

    validator = QualityValidator(
        document_metadata
    )

    report = validator.validate_document(

        elements=all_elements,

        total_pages=total_pages,

        is_repaired=is_repaired
    )

    # 5. Afficher le rapport

    print("\n--- RAPPORT DE QUALITE ---")

    print(
        json.dumps(
            report.to_dict(),
            indent=4,
            ensure_ascii=False
        )
    )

    # 6. Sauvegarder le rapport

    report_path = (
        output_directory / "quality_report.json"
    )

    with report_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report.to_dict(),
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nRapport genere :", report_path)

    # 7. Tester le resultat

    if not report.is_valid:

        print("\n[ERROR] Validation echouee")

        raise SystemExit(1)

    print("\n[OK] Validation de qualite terminee")


if __name__ == "__main__":

    main()