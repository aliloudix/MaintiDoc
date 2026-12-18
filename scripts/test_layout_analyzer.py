import json

from collections import Counter

from backend.config import (
    RAW_DIR,
    PREPARED_DIR,
    CORPUS_MANIFEST
)

from backend.schemas.ingestion import (
    DocumentMetadata
)

from backend.schemas.preprocessing import (
    LayoutBlock
)

from backend.ingestion.pdf_loader import (
    PDFLoader
)

from backend.preprocessing.layout_analyzer import (
    LayoutAnalyzer
)


def main():

    print("=" * 60)
    print("MAINTIDOC - LAYOUT ANALYSIS")
    print("=" * 60)

    with CORPUS_MANIFEST.open(
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    metadata = DocumentMetadata.model_validate(
        manifest["documents"][0]
    )

    prepared_directory = (

        PREPARED_DIR

        / metadata.document_id

        / metadata.revision
    )

    cleaned_path = (
        prepared_directory / "cleaned_texts.json"
    )

    with cleaned_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        cleaned_report = json.load(file)

    loader = PDFLoader(
        RAW_DIR / metadata.filename
    )

    if (
        cleaned_report["document_id"] != metadata.document_id

        or cleaned_report["revision"] != metadata.revision

        or cleaned_report["source_sha256"]
        != loader.calculate_sha256()
    ):

        raise RuntimeError(
            "Le rapport ne correspond pas au PDF."
        )

    page_bounds = {}

    with loader.load() as document:

        for page in document:

            rect = (
                page.rect * page.derotation_matrix
            )

            page_bounds[page.number + 1] = list(rect)

    blocks = []

    for item in cleaned_report["texts"]:

        text = item["cleaning"]["cleaned_text"]

        if not text.strip():

            continue

        if (
            item["document_id"] != metadata.document_id

            or item["revision"] != metadata.revision

            or set(item["access_groups"])
            != set(metadata.access_groups)
        ):

            raise RuntimeError(
                "Metadonnees ou permissions incoherentes."
            )

        blocks.append(

            LayoutBlock(

                source_id=item["source_id"],

                document_id=item["document_id"],

                revision=item["revision"],

                page_number=item["page_number"],

                text=text,

                bbox=item.get("bbox"),

                source_type=item["source_type"],

                access_groups=item["access_groups"],

                metadata={

                    "extraction_method": item.get(
                        "extraction_method"
                    ),

                    "average_confidence": item.get(
                        "average_confidence"
                    ),

                    "cleaning_operations": item[
                        "cleaning"
                    ]["operations"]
                }
            )
        )

    if not blocks:

        raise RuntimeError(
            "Aucun bloc textuel disponible."
        )

    analyzer = LayoutAnalyzer()

    results = analyzer.analyze_document(
        blocks,
        page_bounds
    )

    statistics = Counter(

        block.layout_type.value

        for block in results
    )

    retained = [

        block

        for block in results

        if block.include_in_chunking
    ]

    excluded = [

        block

        for block in results

        if not block.include_in_chunking
    ]

    report = {

        "document_id": metadata.document_id,

        "revision": metadata.revision,

        "source_sha256": cleaned_report["source_sha256"],

        "total_pages": len(page_bounds),

        "total_blocks": len(results),

        "retained_blocks": len(retained),

        "excluded_blocks": len(excluded),

        "statistics": {

            "headers": statistics["header"],

            "footers": statistics["footer"],

            "headings": statistics["heading"],

            "captions": statistics["caption"],

            "body": statistics["body"]
        },

        "blocks": [

            block.model_dump(mode="json")

            for block in results
        ]
    }

    output_path = (

        prepared_directory

        / "layout_analysis.json"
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

    print("\nSTATISTIQUES")

    print("-" * 60)

    print("Total blocs :", len(results))

    print("En-tetes :", statistics["header"])

    print("Pieds de page :", statistics["footer"])

    print("Titres :", statistics["heading"])

    print("Legendes :", statistics["caption"])

    print("Contenu principal :", statistics["body"])

    print("Blocs conserves :", len(retained))

    print("Blocs exclus :", len(excluded))

    print("\nTITRES DETECTES")

    for block in results:

        if block.layout_type.value == "heading":

            print(

                f"Page {block.page_number} | "

                f"Niveau {block.heading_level} | "

                f"{block.text}"
            )

    print("\nBLOCS EXCLUS")

    for block in excluded:

        print(

            f"Page {block.page_number} | "

            f"{block.layout_type.value} | "

            f"{block.text[:150]}"
        )

    print("\nRapport :", output_path)

    print("\n[OK] Analyse structurelle terminee")


if __name__ == "__main__":

    main()