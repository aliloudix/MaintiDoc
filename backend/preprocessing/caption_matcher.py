import re

from collections import defaultdict

import pymupdf

from backend.config import (
    CAPTION_MAX_DISTANCE,
    CAPTION_MIN_SCORE,
    CAPTION_MIN_HORIZONTAL_OVERLAP,
    OCR_IMAGE_MIN_OVERLAP
)

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)

from backend.schemas.preprocessing import (
    LayoutBlock,
    LayoutType,
    CaptionMatch,
    EnrichedImage,
    OCRResult,
    OCRMode
)


class CaptionMatcher:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.document_metadata = document_metadata

        self.max_distance = CAPTION_MAX_DISTANCE

        self.min_score = CAPTION_MIN_SCORE

        self.min_horizontal_overlap = (
            CAPTION_MIN_HORIZONTAL_OVERLAP
        )

        self.min_ocr_overlap = (
            OCR_IMAGE_MIN_OVERLAP
        )

        if self.max_distance <= 0:
            raise ValueError("Distance maximale invalide.")

        for value in (
            self.min_score,
            self.min_horizontal_overlap,
            self.min_ocr_overlap
        ):
            if not 0 <= value <= 1:
                raise ValueError("Seuil invalide.")

    @staticmethod
    def extract_figure_id(
        text: str
    ) -> str | None:

        match = re.match(

            r"^\s*(?:fig(?:ure)?\.?)"
            r"\s*[-:]?\s*(\d+(?:[.-]\d+)*)",

            text,

            flags=re.IGNORECASE
        )

        if match:

            return f"FIG-{match.group(1)}"

        return None

    @staticmethod
    def horizontal_overlap(
        first: pymupdf.Rect,
        second: pymupdf.Rect
    ) -> float:

        overlap = max(

            0.0,

            min(first.x1, second.x1)
            - max(first.x0, second.x0)
        )

        minimum_width = min(
            first.width,
            second.width
        )

        if minimum_width <= 0:

            return 0.0

        return min(
            overlap / minimum_width,
            1.0
        )

    @staticmethod
    def vertical_distance(
        image_rect: pymupdf.Rect,
        caption_rect: pymupdf.Rect
    ) -> tuple[float, str]:

        if caption_rect.y0 >= image_rect.y1:

            return (
                caption_rect.y0 - image_rect.y1,
                "below"
            )

        if caption_rect.y1 <= image_rect.y0:

            return (
                image_rect.y0 - caption_rect.y1,
                "above"
            )

        return 0.0, "overlapping"

    @staticmethod
    def region_overlap(
        first: pymupdf.Rect,
        second: pymupdf.Rect
    ) -> float:

        intersection = first & second

        minimum_area = min(

            first.get_area(),

            second.get_area()
        )

        if minimum_area <= 0:

            return 0.0

        return min(

            intersection.get_area() / minimum_area,

            1.0
        )

    def calculate_match(
        self,
        image: ExtractedElement,
        caption: LayoutBlock
    ) -> CaptionMatch | None:

        if image.page_number != caption.page_number:

            return None

        if (
            image.document_id != caption.document_id
            or image.revision != caption.revision
        ):

            return None

        if set(image.access_groups) != set(
            caption.access_groups
        ):

            return None

        if not image.bbox or not caption.bbox:

            return None

        figure_id = self.extract_figure_id(
            caption.text
        )

        # Ne pas associer une legende de tableau
        # a une figure.

        if figure_id is None:

            return None

        image_rect = pymupdf.Rect(
            image.bbox
        )

        caption_rect = pymupdf.Rect(
            caption.bbox
        )

        distance, position = self.vertical_distance(

            image_rect,

            caption_rect
        )

        if position == "overlapping":

            return None

        if distance > self.max_distance:

            return None

        overlap = self.horizontal_overlap(

            image_rect,

            caption_rect
        )

        if overlap < self.min_horizontal_overlap:

            return None

        distance_score = max(

            0.0,

            1 - distance / self.max_distance
        )

        position_score = (

            1.0

            if position == "below"

            else 0.5
        )

        score = (

            0.5 * distance_score

            + 0.3 * overlap

            + 0.2 * position_score
        )

        if score < self.min_score:

            return None

        return CaptionMatch(

            caption_source_id=caption.source_id,

            caption_text=caption.text,

            figure_id=figure_id,

            score=round(score, 4),

            vertical_distance=round(distance, 3),

            horizontal_overlap=round(overlap, 4),

            position=position
        )

    def match_captions(
        self,
        images: list[ExtractedElement],
        blocks: list[LayoutBlock]
    ) -> dict[str, CaptionMatch]:

        captions_by_page = defaultdict(list)

        for block in blocks:

            if (
                block.layout_type == LayoutType.CAPTION
                and block.include_in_chunking
            ):

                captions_by_page[
                    block.page_number
                ].append(block)

        candidates = []

        for image in images:

            for caption in captions_by_page[
                image.page_number
            ]:

                match = self.calculate_match(

                    image,

                    caption
                )

                if match is not None:

                    candidates.append(
                        (image.element_id, match)
                    )

        # Les associations les plus fortes
        # sont traitees en premier.

        candidates.sort(

            key=lambda item: (

                -item[1].score,

                item[1].vertical_distance,

                item[0],

                item[1].caption_source_id
            )
        )

        matches = {}

        used_captions = set()

        for image_id, match in candidates:

            if image_id in matches:

                continue

            if match.caption_source_id in used_captions:

                continue

            matches[image_id] = match

            used_captions.add(
                match.caption_source_id
            )

        return matches

    def find_image_ocr(
        self,
        image: ExtractedElement,
        ocr_results: list[OCRResult]
    ) -> list[OCRResult]:

        if not image.bbox:

            return []

        image_rect = pymupdf.Rect(
            image.bbox
        )

        matches = []

        for result in ocr_results:

            if result.status != "completed":

                continue

            if result.mode != OCRMode.IMAGES_ONLY:

                continue

            if result.page_number != image.page_number:

                continue

            if (
                result.document_id != image.document_id
                or result.revision != image.revision
            ):

                continue

            overlap = self.region_overlap(

                image_rect,

                pymupdf.Rect(result.bbox)
            )

            if overlap >= self.min_ocr_overlap:

                matches.append(result)

        return sorted(

            matches,

            key=lambda result: result.region_index
        )

    @staticmethod
    def find_section(
        image: ExtractedElement,
        blocks: list[LayoutBlock]
    ) -> LayoutBlock | None:

        if not image.bbox:

            return None

        candidates = []

        for block in blocks:

            if block.layout_type != LayoutType.HEADING:

                continue

            if not block.include_in_chunking:

                continue

            if (
                block.document_id != image.document_id
                or block.revision != image.revision
            ):

                continue

            if set(block.access_groups) != set(
                image.access_groups
            ):

                continue

            if block.page_number < image.page_number:

                candidates.append(block)

            elif (
                block.page_number == image.page_number
                and block.bbox
                and block.bbox[3] <= image.bbox[1]
            ):

                candidates.append(block)

        if not candidates:

            return None

        return max(

            candidates,

            key=lambda block: (

                block.page_number,

                block.bbox[1] if block.bbox else 0
            )
        )

    def enrich_images(
        self,
        images: list[ExtractedElement],
        blocks: list[LayoutBlock],
        ocr_results: list[OCRResult]
    ) -> list[EnrichedImage]:

        expected_groups = set(
            self.document_metadata.access_groups
        )

        for image in images:

            if image.element_type != ElementType.IMAGE:

                raise ValueError(
                    "Element non visuel."
                )

            if (
                image.document_id
                != self.document_metadata.document_id

                or image.revision
                != self.document_metadata.revision

                or set(image.access_groups)
                != expected_groups
            ):

                raise ValueError(
                    "Metadonnees image incoherentes."
                )

            if not image.bbox:

                raise ValueError(
                    f"Bbox absente : {image.element_id}"
                )

        matches = self.match_captions(
            images,
            blocks
        )

        enriched_images = []

        for image in images:

            match = matches.get(
                image.element_id
            )

            section = self.find_section(

                image,

                blocks
            )

            image_ocr = self.find_image_ocr(

                image,

                ocr_results
            )

            ocr_text = "\n".join(

                dict.fromkeys(

                    result.text.strip()

                    for result in image_ocr

                    if result.text.strip()
                )
            )

            words = [

                word

                for result in image_ocr

                for word in result.words
            ]

            average_confidence = (

                round(

                    sum(
                        word.confidence
                        for word in words
                    ) / len(words),

                    2
                )

                if words

                else None
            )

            context_parts = [

                f"Document : "
                f"{self.document_metadata.title}",

                f"Equipement : {image.equipment_type}"
            ]

            if section:

                context_parts.append(
                    f"Section : {section.text}"
                )

            if match:

                context_parts.append(
                    f"Figure : {match.caption_text}"
                )

            if ocr_text:

                context_parts.append(
                    f"Texte OCR : {ocr_text}"
                )

            enriched = EnrichedImage(

                element_id=image.element_id,

                document_id=image.document_id,

                revision=image.revision,

                page_number=image.page_number,

                equipment_type=image.equipment_type,

                equipment_id=image.equipment_id,

                bbox=image.bbox,

                storage_key=image.storage_key,

                figure_id=(
                    match.figure_id if match else None
                ),

                caption=(
                    match.caption_text if match else None
                ),

                caption_source_id=(
                    match.caption_source_id
                    if match else None
                ),

                caption_score=(
                    match.score if match else None
                ),

                ocr_text=ocr_text,

                ocr_source_ids=[

                    f"{result.document_id}:"
                    f"{result.revision}:"
                    f"P{result.page_number:03d}:"
                    f"OCR:{result.region_index:03d}"

                    for result in image_ocr
                ],

                ocr_average_confidence=average_confidence,

                section_title=(
                    section.text if section else None
                ),

                section_source_id=(
                    section.source_id if section else None
                ),

                contextual_text="\n".join(
                    context_parts
                ),

                access_groups=list(
                    image.access_groups
                ),

                matching_status=(
                    "matched" if match else "unmatched"
                ),

                metadata={

                    **image.metadata,

                    "caption_matching_method":
                        "spatial_heuristic",

                    "ocr_region_count":
                        len(image_ocr)
                }
            )

            enriched_images.append(enriched)

            print(

                f"Page {image.page_number:03d} | "

                f"Image {image.element_index:03d} | "

                f"Figure : {enriched.figure_id} | "

                f"Score : {enriched.caption_score} | "

                f"OCR : {len(ocr_text)} caracteres"
            )

        return enriched_images