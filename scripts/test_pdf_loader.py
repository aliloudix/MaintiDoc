import json

from backend.config import RAW_DIR

from backend.ingestion.pdf_loader import PDFLoader


def main():

    file_path = (
        RAW_DIR /
        "Manuel_Maintenance_SAN_Projet_Integrateur.pdf"
    )

    loader = PDFLoader(file_path)

    print("=" * 50)
    print("MAINTIDOC - TEST PDF LOADER")
    print("=" * 50)

    information = loader.get_document_info()

    print(
        json.dumps(
            information,
            indent=4,
            ensure_ascii=False
        )
    )

    with loader.load() as document:

        print("\nNombre de pages :", document.page_count)

        first_page = document[0]

        print("\n--- APERCU PREMIERE PAGE ---")

        print(first_page.get_text()[:500])

    print("\n[OK] PDF Loader operationnel")


if __name__ == "__main__":

    main()