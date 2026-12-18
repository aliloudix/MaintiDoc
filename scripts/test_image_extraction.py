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

from backend.ingestion.image_extractor import (
    ImageExtractor
)


def main():

    print("=" * 60)
    print("MAINTIDOC - EXTRACTION DES IMAGES")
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

    extractor = ImageExtractor(
        document_metadata
    )

    with loader.load() as document:

        elements = extractor.extract_document(
            document
        )

    print("\n" + "=" * 60)

    print("Document :", document_metadata.document_id)

    print("Revision :", document_metadata.revision)

    print("Nombre d'images :", len(elements))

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
        output_directory / "image_elements.json"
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
            indent=4,
            ensure_ascii=False
        )

    print("\n--- IMAGES EXTRAITES ---")

    for element in elements:

        print(
            f"{element.element_id} | "
            f"{element.metadata['width']} x "
            f"{element.metadata['height']} | "
            f"{element.metadata['page_figure_references']}"
        )

    if not elements:

        print(
            "[WARNING] Aucune image integree detectee."
        )

    else:

        print("\n--- PREMIERE IMAGE ---")

        print(
            elements[0].model_dump_json(indent=4)
        )

    print("\nFichier genere :", output_file)

    print("\n[OK] Extraction des images terminee")


if __name__ == "__main__":

    main()