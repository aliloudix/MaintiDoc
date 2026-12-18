import pytesseract

from PIL import Image, ImageDraw, ImageFont

from backend.config import (
    TESSERACT_CMD,
    OCR_LANGUAGES
)


def main():

    print("=" * 60)
    print("MAINTIDOC - OCR ENVIRONMENT CHECK")
    print("=" * 60)

    pytesseract.pytesseract.tesseract_cmd = (
        TESSERACT_CMD
    )

    # 1. Verification du moteur

    version = pytesseract.get_tesseract_version()

    print("[OK] Tesseract :", version)

    # 2. Verification des langues

    available_languages = (
        pytesseract.get_languages(config="")
    )

    print("Langues disponibles :", available_languages)

    required_languages = OCR_LANGUAGES.split("+")

    missing_languages = [

        language

        for language in required_languages

        if language not in available_languages
    ]

    if missing_languages:

        raise RuntimeError(
            f"Langues manquantes : {missing_languages}"
        )

    print("[OK] Langues OCR disponibles")

    # 3. Creation d'une image artificielle

    image = Image.new(
        "RGB",
        (1000, 250),
        "white"
    )

    draw = ImageDraw.Draw(image)

    try:

        font = ImageFont.truetype(
            "arial.ttf",
            48
        )

    except OSError:

        font = ImageFont.load_default(
            size=48
        )

    draw.text(
        (50, 80),
        "MaintiDoc SAN 2000",
        fill="black",
        font=font
    )

    # 4. Reconnaissance OCR

    extracted_text = pytesseract.image_to_string(

        image,

        lang=OCR_LANGUAGES,

        config="--psm 7",

        timeout=30
    )

    print("\nTexte reconnu :")

    print(extracted_text.strip())

    # 5. Validation

    normalized_text = extracted_text.lower()

    if (
        "maintidoc" not in normalized_text
        or "2000" not in normalized_text
    ):

        raise RuntimeError(
            "Le test OCR a echoue."
        )

    print("\n[OK] OCR operationnel")


if __name__ == "__main__":

    main()