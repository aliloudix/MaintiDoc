import pymupdf

from pypdf import PdfReader

from backend.config import RAW_DIR


def main():

    file_path = (
        RAW_DIR /
        "Manuel_Maintenance_SAN_Projet_Integrateur.pdf"
    )

    print("=" * 65)
    print("MAINTIDOC - COMPARAISON DES EXTRACTEURS PDF")
    print("=" * 65)

    reader = PdfReader(
        file_path,
        strict=False
    )

    with pymupdf.open(file_path) as document:

        print("Pages PyMuPDF :", document.page_count)
        print("Pages pypdf :", len(reader.pages))

        total_mupdf = 0
        total_pypdf = 0

        for index, page in enumerate(document):

            print("\n" + "-" * 65)
            print(f"PAGE {index + 1}")
            print("-" * 65)

            # Extraction PyMuPDF
            try:

                text_mupdf = page.get_text("text")

                print(
                    "PyMuPDF :",
                    len(text_mupdf.strip()),
                    "caracteres"
                )

                total_mupdf += len(text_mupdf.strip())

            except Exception as error:

                print("[ERROR] PyMuPDF :", error)

            # Extraction pypdf
            try:

                text_pypdf = (
                    reader.pages[index].extract_text()
                    or ""
                )

                print(
                    "pypdf :",
                    len(text_pypdf.strip()),
                    "caracteres"
                )

                total_pypdf += len(text_pypdf.strip())

                print(
                    "Apercu pypdf :",
                    repr(text_pypdf[:150])
                )

            except Exception as error:

                print("[ERROR] pypdf :", error)

        print("\n" + "=" * 65)

        print("Total caracteres PyMuPDF :", total_mupdf)

        print("Total caracteres pypdf :", total_pypdf)

        print("=" * 65)


if __name__ == "__main__":

    main()