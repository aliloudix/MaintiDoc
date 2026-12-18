import json

from backend.config import (
    RAW_DIR,
    PROCESSED_DIR,
    CORPUS_MANIFEST
)

from backend.core.database import (
    SessionLocal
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

from backend.repositories.document_repository import (
    DocumentRepository
)


def main():

    print("=" * 60)
    print("MAINTIDOC - TEST DOCUMENT REPOSITORY")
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

    # 2. Recuperer les informations du PDF

    loader = PDFLoader(
        RAW_DIR / metadata.filename
    )

    document_info = loader.get_document_info()

    with loader.load() as pdf:

        is_repaired = pdf.is_repaired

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

        file_path = output_directory / filename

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

    # 4. Valider les elements

    validator = QualityValidator(metadata)

    report = validator.validate_document(

        elements=all_elements,

        total_pages=document_info["total_pages"],

        is_repaired=is_repaired
    )

    if not report.is_valid:

        raise RuntimeError(
            f"Validation echouee : {report.errors}"
        )

    print("[OK] Controle de qualite")

    # 5. Ouvrir une session PostgreSQL

    db = SessionLocal()

    repository = DocumentRepository(db)

    try:

        # Verifier que le document n'existe pas

        if repository.document_exists(

            metadata.document_id,

            metadata.revision
        ):

            raise RuntimeError(
                "Document deja present. "
                "Le test ne modifiera pas les donnees existantes."
            )

        # 6. Creer le document

        storage_key = (

            f"documents/"

            f"{metadata.document_id}/"

            f"{metadata.revision}/"

            f"{metadata.filename}"
        )

        document = repository.create_document(

            metadata=metadata,

            sha256=document_info["sha256"],

            storage_key=storage_key,

            total_pages=document_info["total_pages"]
        )

        print("\n[OK] Document cree")

        print("UUID :", document.id)

        print("Document ID :", document.document_id)

        # 7. Mettre a jour le statut

        repository.update_status(
            document,
            "processing"
        )

        # 8. Ajouter les elements

        database_elements = repository.add_elements(

            document,

            all_elements
        )

        print(
            "[OK] Elements inseres :",
            len(database_elements)
        )

        # 9. Verifier les statistiques

        total = repository.count_elements(
            document
        )

        statistics = repository.get_element_statistics(
            document
        )

        print("\n--- STATISTIQUES POSTGRESQL ---")

        print("Total :", total)

        for element_type, count in statistics.items():

            print(f"{element_type} : {count}")

        if total != len(all_elements):

            raise RuntimeError(
                "Nombre d'elements incorrect."
            )

        # 10. Tester la lecture

        saved_elements = repository.get_elements(
            document
        )

        if len(saved_elements) != len(all_elements):

            raise RuntimeError(
                "Erreur de lecture des elements."
            )

        first_element = repository.get_element_by_id(
            all_elements[0].element_id
        )

        if first_element is None:

            raise RuntimeError(
                "Element introuvable."
            )

        print("[OK] Lecture des elements")

        # 11. Tester la prevention des doublons

        try:

            repository.create_document(

                metadata=metadata,

                sha256=document_info["sha256"],

                storage_key=storage_key,

                total_pages=document_info["total_pages"]
            )

        except ValueError:

            print("[OK] Doublon refuse")

        else:

            raise RuntimeError(
                "Le doublon n'a pas ete refuse."
            )

        # 12. Finaliser le statut

        repository.update_status(
            document,
            "completed"
        )

        print("Statut :", document.status)

        print("\n[OK] Tous les tests sont passes")

    finally:

        # Annuler volontairement les modifications

        db.rollback()

        db.close()

        print(
            "\n[OK] Rollback effectue : "
            "aucune donnee de test conservee."
        )


if __name__ == "__main__":

    main()