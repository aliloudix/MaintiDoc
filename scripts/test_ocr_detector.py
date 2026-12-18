import json

from collections import Counter

from backend.config import (
    RAW_DIR,
    OCR_DIR,
    CORPUS_MANIFEST
)

from backend.schemas.ingestion import (
    DocumentMetadata
)

from backend.ingestion.pdf_loader import (
    PDFLoader
)

from backend.preprocessing.ocr_detector import (
    OCRDetector
)


def main():

    print("=" * 60)
    print("MAINTIDOC - OCR DETECTION")
    print("=" * 60)

    with CORPUS_MANIFEST.open(
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    metadata = DocumentMetadata.model_validate(
        manifest["documents"][0]
    )

    pdf_path = RAW_DIR / metadata.filename

    loader = PDFLoader(pdf_path)

    detector = OCRDetector()

    with loader.load() as document:

        decisions = detector.analyze_document(
            document
        )

    statistics = Counter(
        decision.mode.value
        for decision in decisions
    )

    report = {

        "document_id": metadata.document_id,

        "revision": metadata.revision,

        "total_pages": len(decisions),

        "pages_requiring_ocr": sum(
            decision.requires_ocr
            for decision in decisions
        ),

        "statistics": {
            "none": statistics["none"],
            "full_page": statistics["full_page"],
            "images_only": statistics["images_only"]
        },

        "decisions": [

            decision.model_dump(mode="json")

            for decision in decisions
        ]
    }

    output_directory = (
        OCR_DIR
        / metadata.document_id
        / metadata.revision
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        output_directory
        / "ocr_detection_report.json"
    )

    with output_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 60)
    print("STATISTIQUES OCR")
    print("=" * 60)

    print("Total pages :", len(decisions))

    print(
        "Sans OCR :",
        statistics["none"]
    )

    print(
        "OCR complet :",
        statistics["full_page"]
    )

    print(
        "OCR images :",
        statistics["images_only"]
    )

    print("\nRapport :", output_path)

    print("\n[OK] Detection OCR terminee")


if __name__ == "__main__":

    main()