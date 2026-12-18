import json

from backend.config import (
    RAW_DIR,
    PROCESSED_DIR,
    CORPUS_MANIFEST
)

from backend.schemas.ingestion import (
    DocumentMetadata
)

from backend.ingestion.pdf_loader import (
    PDFLoader
)

from backend.ingestion.text_extractor import (
    TextExtractor
)


def main():

    print("=" * 60)
    print("MAINTIDOC - EXTRACTION TEXTUELLE")
    print("=" * 60)

    # 1. Charger le manifeste du corpus
    with CORPUS_MANIFEST.open(
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    # 2. Valider les metadonnees
    document_metadata = DocumentMetadata.model_validate(
        manifest["documents"][0]
    )

    # 3. Recuperer le chemin du PDF
    file_path = (
        RAW_DIR / document_metadata.filename
    )

    # 4. Initialiser les composants
    loader = PDFLoader(file_path)

    extractor = TextExtractor(
        document_metadata
    )

    # 5. Extraire le texte
    with loader.load() as document:

        elements = extractor.extract_document(
            document
        )

    if not elements:

        raise RuntimeError(
            "Aucun texte extrait."
        )

    # 6. Calculer les statistiques
    total_words = sum(
        element.metadata["word_count"]
        for element in elements
    )

    total_characters = sum(
        element.metadata["character_count"]
        for element in elements
    )

    print("\n" + "=" * 60)

    print("Document :", document_metadata.document_id)

    print("Revision :", document_metadata.revision)

    print("Blocs textuels :", len(elements))

    print("Nombre de mots :", total_words)

    print("Nombre de caracteres :", total_characters)

    # 7. Creer le dossier de destination
    output_directory = (
        PROCESSED_DIR /
        document_metadata.document_id /
        document_metadata.revision
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        output_directory / "text_elements.json"
    )

    # 8. Enregistrer les elements en JSON
    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            [
                element.model_dump(mode="json")
                for element in elements
            ],
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nFichier genere :", output_file)

    # 9. Afficher le premier element
    print("\n--- PREMIER ELEMENT ---")

    print(
        elements[0].model_dump_json(
            indent=4
        )
    )

    print("\n[OK] Extraction textuelle terminee")


if __name__ == "__main__":

    main()