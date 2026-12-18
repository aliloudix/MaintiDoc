import json
import time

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

from backend.preprocessing.ocr_service import (
    OCRService
)


def main():

    start_time = time.perf_counter()

    print("=" * 60)
    print("MAINTIDOC - OCR SERVICE")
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

        print("\nDETECTION OCR\n")

        decisions = detector.analyze_document(
            document
        )

        if any(
            decision.requires_ocr
            for decision in decisions
        ):

            service = OCRService(metadata)

            print("\nEXECUTION OCR\n")

            results = service.process_document(

                document,

                decisions
            )

        else:

            results = []

    statistics = Counter(

        result.status

        for result in results
    )

    total_words = sum(

        result.total_words

        for result in results
    )

    rejected_words = sum(

        result.rejected_words

        for result in results
    )

    average_confidence = (

        sum(

            word.confidence

            for result in results

            for word in result.words

        ) / total_words

        if total_words > 0

        else 0.0
    )

    execution_time = round(

        time.perf_counter() - start_time,

        3
    )

    report = {

        "document_id": metadata.document_id,

        "revision": metadata.revision,

        "source_sha256": loader.calculate_sha256(),

        "access_groups": metadata.access_groups,

        "total_pages": len(decisions),

        "total_regions": len(results),

        "completed_regions": statistics["completed"],

        "empty_regions": statistics["no_text"],

        "failed_regions": statistics["failed"],

        "total_words": total_words,

        "rejected_words": rejected_words,

        "average_confidence": round(
            average_confidence,
            2
        ),

        "execution_time_seconds": execution_time,

        "results": [

            result.model_dump(mode="json")

            for result in results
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

        / "ocr_results.json"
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

    print("Pages :", len(decisions))

    print("Regions OCR :", len(results))

    print(
        "Regions traitees :",
        statistics["completed"]
    )

    print(
        "Regions sans texte :",
        statistics["no_text"]
    )

    print(
        "Regions en echec :",
        statistics["failed"]
    )

    print("Mots reconnus :", total_words)

    print("Mots rejetes :", rejected_words)

    print(
        "Confiance moyenne :",
        round(average_confidence, 2),
        "%"
    )

    print("Temps total :", execution_time, "s")

    print("Rapport :", output_path)

    print("\nEXEMPLES DE TEXTES OCR\n")

    for result in results:

        if result.status == "completed":

            print("-" * 60)

            print(
                f"Page {result.page_number} "
                f"| Region {result.region_index}"
            )

            print(result.text[:500])

    if statistics["failed"] > 0:

        raise SystemExit(
            "[ERROR] Certaines regions OCR "
            "ont echoue. Consulter le rapport."
        )

    print("\n[OK] Traitement OCR termine")


if __name__ == "__main__":

    main()