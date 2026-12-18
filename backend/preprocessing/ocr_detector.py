import pymupdf

from backend.config import (
    OCR_ENABLED,
    OCR_MIN_TEXT_LENGTH,
    OCR_MIN_IMAGE_COVERAGE,
    OCR_MIN_IMAGE_AREA_RATIO,
    OCR_MIN_ALPHANUMERIC_RATIO
)

from backend.schemas.preprocessing import (
    OCRMode,
    OCRDecision
)


class OCRDetector:

    def __init__(self):

        self.enabled = OCR_ENABLED

        self.min_text_length = (
            OCR_MIN_TEXT_LENGTH
        )

        self.min_image_coverage = (
            OCR_MIN_IMAGE_COVERAGE
        )

        self.min_image_area_ratio = (
            OCR_MIN_IMAGE_AREA_RATIO
        )

        self.min_alphanumeric_ratio = (
            OCR_MIN_ALPHANUMERIC_RATIO
        )

    @staticmethod
    def calculate_alphanumeric_ratio(
        text: str
    ) -> float:

        characters = [
            character
            for character in text
            if not character.isspace()
        ]

        if not characters:

            return 0.0

        valid_characters = sum(
            character.isalnum()
            for character in characters
        )

        return (
            valid_characters / len(characters)
        )

    @staticmethod
    def calculate_union_area(
        rectangles: list[pymupdf.Rect]
    ) -> float:

        if not rectangles:

            return 0.0

        x_coordinates = sorted({
            coordinate
            for rect in rectangles
            for coordinate in (rect.x0, rect.x1)
        })

        total_area = 0.0

        for left, right in zip(
            x_coordinates,
            x_coordinates[1:]
        ):

            intervals = sorted([
                (rect.y0, rect.y1)
                for rect in rectangles
                if rect.x0 < right
                and rect.x1 > left
            ])

            if not intervals:

                continue

            start, end = intervals[0]

            covered_height = 0.0

            for next_start, next_end in intervals[1:]:

                if next_start <= end:

                    end = max(end, next_end)

                else:

                    covered_height += end - start

                    start = next_start

                    end = next_end

            covered_height += end - start

            total_area += (
                right - left
            ) * covered_height

        return total_area

    def analyze_images(
        self,
        page: pymupdf.Page
    ) -> dict:

        page_rect = (
            page.rect * page.derotation_matrix
        )

        page_area = page_rect.get_area()

        images = page.get_image_info()

        rectangles = []

        significant_regions = []

        for image in images:

            bbox = image.get("bbox")

            if not bbox:

                continue

            rect = pymupdf.Rect(bbox)

            rect = rect & page_rect

            if rect.is_empty:

                continue

            rectangles.append(rect)

            area_ratio = (
                rect.get_area() / page_area
                if page_area > 0
                else 0.0
            )

            if area_ratio >= self.min_image_area_ratio:

                significant_regions.append([
                    rect.x0,
                    rect.y0,
                    rect.x1,
                    rect.y1
                ])

        total_image_area = (
            self.calculate_union_area(rectangles)
        )

        image_coverage = (
            total_image_area / page_area
            if page_area > 0
            else 0.0
        )

        return {
            "image_count": len(images),

            "image_coverage": min(
                image_coverage,
                1.0
            ),

            "image_regions": significant_regions
        }

    def analyze_page(
        self,
        page: pymupdf.Page
    ) -> OCRDecision:

        native_text = page.get_text(
            "text"
        ).strip()

        text_length = len(native_text)

        alphanumeric_ratio = (
            self.calculate_alphanumeric_ratio(
                native_text
            )
        )

        image_analysis = self.analyze_images(
            page
        )

        image_count = image_analysis[
            "image_count"
        ]

        image_coverage = image_analysis[
            "image_coverage"
        ]

        image_regions = image_analysis[
            "image_regions"
        ]

        mode = OCRMode.NONE

        reason = "Texte natif exploitable."

        insufficient_text = (
            text_length < self.min_text_length
        )

        poor_text_quality = (
            text_length > 0
            and alphanumeric_ratio
            < self.min_alphanumeric_ratio
        )

        if not self.enabled:

            reason = "OCR desactive."

        elif (
            insufficient_text
            or poor_text_quality
        ) and (
            image_coverage >= self.min_image_coverage
        ):

            mode = OCRMode.FULL_PAGE

            reason = (
                "Page probablement scannee."
            )

        elif (
            insufficient_text
            or poor_text_quality
        ) and (
            image_count > 0
            or len(page.get_drawings()) > 0
            or poor_text_quality
        ):

            mode = OCRMode.FULL_PAGE

            reason = (
                "Texte insuffisant ou de mauvaise "
                "qualite avec contenu a analyser."
            )

        elif image_regions:

            mode = OCRMode.IMAGES_ONLY

            reason = (
                "Texte natif disponible avec "
                "images significatives."
            )

        elif insufficient_text:

            reason = (
                "Page vide ou contenant peu "
                "de texte sans contenu visuel detecte."
            )

        return OCRDecision(

            page_number=page.number + 1,

            requires_ocr=(
                mode != OCRMode.NONE
            ),

            mode=mode,

            native_text_length=text_length,

            alphanumeric_ratio=round(
                alphanumeric_ratio,
                4
            ),

            image_count=image_count,

            image_coverage=round(
                image_coverage,
                4
            ),

            image_regions=image_regions,

            reason=reason
        )

    def analyze_document(
        self,
        document: pymupdf.Document
    ) -> list[OCRDecision]:

        decisions = []

        for page in document:

            decision = self.analyze_page(page)

            decisions.append(decision)

            print(
                f"Page {decision.page_number:03d} | "
                f"Mode: {decision.mode.value} | "
                f"Texte: {decision.native_text_length} | "
                f"Images: {decision.image_count} | "
                f"Couverture: "
                f"{decision.image_coverage:.2%}"
            )

        return decisions