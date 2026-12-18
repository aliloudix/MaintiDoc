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

from backend.ingestion.page_renderer import (
    PageRenderer
)


def main():

    print("=" * 60)
    print("MAINTIDOC - RENDU DES PAGES")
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

    renderer = PageRenderer(
        document_metadata,
        dpi=200
    )

    with loader.load() as document:

        total_pages = document.page_count

        elements = renderer.render_document(
            document
        )

    if len(elements) != total_pages:

        raise RuntimeError(
            "Le nombre de pages generees est incorrect."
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
        output_directory / "page_elements.json"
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

    total_size = sum(
        element.metadata["file_size_bytes"]
        for element in elements
    )

    print("\nPages generees :", len(elements))

    print(
        "Taille totale :",
        round(total_size / (1024 * 1024), 2),
        "Mio"
    )

    print("\nFichier genere :", output_file)

    print("\n[OK] Rendu des pages termine")


if __name__ == "__main__":

    main()