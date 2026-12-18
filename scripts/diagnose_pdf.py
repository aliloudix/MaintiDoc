import pymupdf

from backend.config import RAW_DIR


def main():

    file_path = (
        RAW_DIR /
        "Manuel_Maintenance_SAN_Projet_Integrateur.pdf"
    )

    print("=" * 60)
    print("MAINTIDOC - DIAGNOSTIC PDF")
    print("=" * 60)

    print("Version PyMuPDF :", pymupdf.VersionBind)

    with pymupdf.open(file_path) as document:

        print("Nombre de pages :", document.page_count)

        print("PDF repare automatiquement :", document.is_repaired)

        for page in document:

            pymupdf.TOOLS.mupdf_warnings(reset=True)

            print("\n" + "-" * 60)
            print(f"PAGE {page.number + 1}")
            print("-" * 60)

            try:

                text = page.get_text("text")

                print("Caracteres :", len(text.strip()))

                print("Mots :", len(text.split()))

                if text.strip():

                    print("[OK] Texte extrait")

                    print("Apercu :", repr(text[:150]))

                else:

                    print("[WARNING] Aucun texte extrait")

            except Exception as error:

                print("[ERROR] Extraction texte :", error)

            try:

                images = page.get_image_info()

                print("Images :", len(images))

            except Exception as error:

                print("[ERROR] Extraction images :", error)

            try:

                pixmap = page.get_pixmap(
                    dpi=72,
                    alpha=False
                )

                print(
                    "[OK] Rendu page :",
                    pixmap.width,
                    "x",
                    pixmap.height
                )

            except Exception as error:

                print("[ERROR] Rendu page :", error)

            warnings = pymupdf.TOOLS.mupdf_warnings(
                reset=True
            )

            if warnings.strip():

                print("\nAvertissements MuPDF :")
                print(warnings)

    print("\n" + "=" * 60)
    print("DIAGNOSTIC TERMINE")
    print("=" * 60)


if __name__ == "__main__":

    main()