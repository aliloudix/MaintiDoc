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

from backend.ingestion.table_extractor import (
    TableExtractor
)


def main():

    print("=" * 60)
    print("MAINTIDOC - EXTRACTION DES TABLEAUX")
    print("=" * 60)

    with CORPUS_MANIFEST.open(
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    document_metadata = DocumentMetadata.model_validate(
        manifest["documents"][0]
    )

    file_path = (
        RAW_DIR /
        document_metadata.filename
    )

    loader = PDFLoader(file_path)

    extractor = TableExtractor(
        document_metadata
    )

    with loader.load() as document:

        elements = extractor.extract_document(
            document
        )

    total_rows = sum(
        element.metadata["data_row_count"]
        for element in elements
    )

    print("\n" + "=" * 60)

    print("Document :", document_metadata.document_id)

    print("Revision :", document_metadata.revision)

    print("Nombre de tableaux :", len(elements))

    print("Nombre de lignes de donnees :", total_rows)

    if not elements:

        raise RuntimeError(
            "Aucun tableau detecte dans le manuel."
        )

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
        output_directory /
        "table_elements.json"
    )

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
            ensure_ascii=False,
            indent=4
        )

    print("\nFichier genere :", output_file)

    print("\n--- PREMIER TABLEAU ---")

    print(elements[0].content)

    print("\n--- METADONNEES ---")

    print(
        elements[0].model_dump_json(
            indent=4
        )
    )

    print("\n[OK] Extraction des tableaux terminee")


if __name__ == "__main__":

    main()