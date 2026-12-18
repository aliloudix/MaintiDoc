import json

from collections import Counter

from backend.config import (
    OCR_DIR,
    PREPARED_DIR,
    CORPUS_MANIFEST
)

from backend.core.database import (
    SessionLocal
)

from backend.repositories.document_repository import (
    DocumentRepository
)

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)

from backend.schemas.preprocessing import (
    LayoutBlock,
    OCRResult
)

from backend.preprocessing.caption_matcher import (
    CaptionMatcher
)


def load_json(path):

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def main():

    print("=" * 60)
    print("MAINTIDOC - CAPTION MATCHING")
    print("=" * 60)

    manifest = load_json(
        CORPUS_MANIFEST
    )

    metadata = DocumentMetadata.model_validate(
        manifest["documents"][0]
    )

    prepared_directory = (

        PREPARED_DIR

        / metadata.document_id

        / metadata.revision
    )

    ocr_directory = (

        OCR_DIR

        / metadata.document_id

        / metadata.revision
    )

    layout_report = load_json(

        prepared_directory
        / "layout_analysis.json"
    )

    ocr_report = load_json(

        ocr_directory
        / "ocr_results.json"
    )

    images = []

    # ==========================================
    # 1. RECUPERATION DES IMAGES
    # ==========================================

    with SessionLocal() as db:

        repository = DocumentRepository(db)

        document = repository.get_document(

            metadata.document_id,

            metadata.revision
        )

        if document is None:

            raise RuntimeError(
                "Document non ingere."
            )

        if document.status != "completed":

            raise RuntimeError(
                "Ingestion non finalisee."
            )

        source_sha256 = document.sha256

        access_groups = list(
            document.access_groups
        )

        if set(access_groups) != set(
            metadata.access_groups
        ):

            raise RuntimeError(
                "Permissions documentaires incoherentes."
            )

        for element in repository.get_elements(
            document
        ):

            if element.element_type != "image":

                continue

            images.append(

                ExtractedElement(

                    element_id=element.element_id,

                    document_id=document.document_id,

                    revision=document.revision,

                    element_type=ElementType.IMAGE,

                    page_number=element.page_number,

                    element_index=element.element_index,

                    content=element.content,

                    storage_key=element.storage_key,

                    bbox=element.bbox,

                    equipment_type=document.equipment_type,

                    equipment_id=document.equipment_id,

                    access_groups=list(
                        element.access_groups
                    ),

                    metadata=dict(
                        element.element_metadata
                    )
                )
            )

    # ==========================================
    # 2. VALIDATION DES RAPPORTS
    # ==========================================

    for report in (
        layout_report,
        ocr_report
    ):

        if (
            report["document_id"] != metadata.document_id

            or report["revision"] != metadata.revision

            or report["source_sha256"] != source_sha256
        ):

            raise RuntimeError(
                "Rapport incompatible avec le document."
            )

    if set(ocr_report["access_groups"]) != set(
        access_groups
    ):

        raise RuntimeError(
            "Permissions OCR incoherentes."
        )

    if ocr_report["failed_regions"] > 0:

        raise RuntimeError(
            "Rapport OCR incomplet."
        )

    # ==========================================
    # 3. CHARGEMENT DES BLOCS
    # ==========================================

    blocks = [

        LayoutBlock.model_validate(item)

        for item in layout_report["blocks"]
    ]

    for block in blocks:

        if (
            block.document_id != metadata.document_id

            or block.revision != metadata.revision

            or set(block.access_groups) != set(access_groups)
        ):

            raise RuntimeError(
                "Bloc documentaire incompatible."
            )

    ocr_results = [

        OCRResult.model_validate(item)

        for item in ocr_report["results"]
    ]

    for result in ocr_results:

        if (
            result.document_id != metadata.document_id

            or result.revision != metadata.revision
        ):

            raise RuntimeError(
                "Resultat OCR incompatible."
            )

    # ==========================================
    # 4. ENRICHISSEMENT
    # ==========================================

    matcher = CaptionMatcher(metadata)

    enriched_images = matcher.enrich_images(

        images,

        blocks,

        ocr_results
    )

    statistics = Counter(

        image.matching_status

        for image in enriched_images
    )

    images_with_ocr = sum(

        bool(image.ocr_text)

        for image in enriched_images
    )

    images_with_section = sum(

        bool(image.section_title)

        for image in enriched_images
    )

    matched_scores = [

        image.caption_score

        for image in enriched_images

        if image.caption_score is not None
    ]

    average_score = (

        sum(matched_scores) / len(matched_scores)

        if matched_scores

        else None
    )

    # ==========================================
    # 5. SAUVEGARDE
    # ==========================================

    report = {

        "document_id": metadata.document_id,

        "revision": metadata.revision,

        "source_sha256": source_sha256,

        "access_groups": access_groups,

        "total_images": len(enriched_images),

        "matched_images": statistics["matched"],

        "unmatched_images": statistics["unmatched"],

        "images_with_ocr": images_with_ocr,

        "images_with_section": images_with_section,

        "average_caption_score": (

            round(average_score, 4)

            if average_score is not None

            else None
        ),

        "images": [

            image.model_dump(mode="json")

            for image in enriched_images
        ]
    }

    prepared_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (

        prepared_directory

        / "enriched_images.json"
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

    print("Images :", len(enriched_images))

    print(
        "Images avec legende :",
        statistics["matched"]
    )

    print(
        "Images sans legende :",
        statistics["unmatched"]
    )

    print("Images avec OCR :", images_with_ocr)

    print("Images avec section :", images_with_section)

    print("Score moyen :", average_score)

    print("\nRapport :", output_path)

    print("\n[OK] Enrichissement des images termine")


if __name__ == "__main__":

    main()