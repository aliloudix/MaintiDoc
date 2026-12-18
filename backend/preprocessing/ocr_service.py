import time

import pymupdf
import pytesseract

from PIL import Image, ImageOps

from pytesseract import Output

from backend.config import (
    TESSERACT_CMD,
    OCR_LANGUAGES,
    OCR_DPI,
    OCR_MIN_CONFIDENCE,
    OCR_TIMEOUT,
    OCR_PAGE_PSM,
    OCR_IMAGE_PSM
)

from backend.schemas.ingestion import (
    DocumentMetadata
)

from backend.schemas.preprocessing import (
    OCRMode,
    OCRDecision,
    OCRWord,
    OCRResult
)


class OCRService:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.document_metadata = document_metadata

        self.languages = OCR_LANGUAGES

        self.dpi = OCR_DPI

        self.min_confidence = OCR_MIN_CONFIDENCE

        self.timeout = OCR_TIMEOUT

        pytesseract.pytesseract.tesseract_cmd = (
            TESSERACT_CMD
        )

        self.validate_environment()

    def validate_environment(self):

        pytesseract.get_tesseract_version()

        available_languages = (
            pytesseract.get_languages(config="")
        )

        required_languages = (
            self.languages.split("+")
        )

        missing_languages = [

            language

            for language in required_languages

            if language not in available_languages
        ]

        if missing_languages:

            raise RuntimeError(
                f"Langues OCR manquantes : "
                f"{missing_languages}"
            )

    @staticmethod
    def preprocess_image(
        image: Image.Image
    ) -> Image.Image:

        # Conversion en niveaux de gris

        image = ImageOps.grayscale(image)

        # Amelioration du contraste

        image = ImageOps.autocontrast(image)

        return image

    def render_region(
        self,
        page: pymupdf.Page,
        region: pymupdf.Rect
    ):

        # Les regions utilisees sont exprimees
        # dans le repere PDF non tourne.

        rotated_region = (
            region * page.rotation_matrix
        )

        pixmap = page.get_pixmap(

            dpi=self.dpi,

            clip=rotated_region,

            colorspace=pymupdf.csRGB,

            alpha=False
        )

        image = Image.frombytes(

            "RGB",

            (pixmap.width, pixmap.height),

            pixmap.samples
        )

        return image, pixmap

    def convert_bbox(
        self,
        page: pymupdf.Page,
        pixmap,
        left: int,
        top: int,
        width: int,
        height: int
    ) -> list[float]:

        scale = self.dpi / 72

        rotated_bbox = pymupdf.Rect(

            (pixmap.x + left) / scale,

            (pixmap.y + top) / scale,

            (pixmap.x + left + width) / scale,

            (pixmap.y + top + height) / scale
        )

        pdf_bbox = (
            rotated_bbox
            * page.derotation_matrix
        )

        return [

            round(pdf_bbox.x0, 3),

            round(pdf_bbox.y0, 3),

            round(pdf_bbox.x1, 3),

            round(pdf_bbox.y1, 3)
        ]

    @staticmethod
    def reconstruct_text(
        words: list[OCRWord]
    ) -> str:

        lines = {}

        for word in words:

            line_key = (

                word.block_number,

                word.paragraph_number,

                word.line_number
            )

            lines.setdefault(
                line_key,
                []
            ).append(word.text)

        return "\n".join(

            " ".join(line_words)

            for line_words in lines.values()
        )

    def recognize_region(
        self,
        page: pymupdf.Page,
        region: pymupdf.Rect,
        mode: OCRMode,
        region_index: int
    ) -> OCRResult:

        start_time = time.perf_counter()

        result = OCRResult(

            document_id=(
                self.document_metadata.document_id
            ),

            revision=(
                self.document_metadata.revision
            ),

            page_number=page.number + 1,

            region_index=region_index,

            mode=mode,

            bbox=list(region),

            language=self.languages,

            dpi=self.dpi
        )

        try:

            if region.is_empty:

                raise ValueError(
                    "Region OCR vide."
                )

            image, pixmap = self.render_region(
                page,
                region
            )

            image = self.preprocess_image(
                image
            )

            psm = (

                OCR_PAGE_PSM

                if mode == OCRMode.FULL_PAGE

                else OCR_IMAGE_PSM
            )

            configuration = (
                f"--oem 3 --psm {psm}"
            )

            data = pytesseract.image_to_data(

                image,

                lang=self.languages,

                config=configuration,

                output_type=Output.DICT,

                timeout=self.timeout
            )

            words = []

            rejected_words = 0

            for index in range(
                len(data["text"])
            ):

                text = str(
                    data["text"][index]
                ).strip()

                if not text:

                    continue

                confidence = float(
                    data["conf"][index]
                )

                if confidence < self.min_confidence:

                    rejected_words += 1

                    continue

                bbox = self.convert_bbox(

                    page=page,

                    pixmap=pixmap,

                    left=int(data["left"][index]),

                    top=int(data["top"][index]),

                    width=int(data["width"][index]),

                    height=int(data["height"][index])
                )

                word = OCRWord(

                    text=text,

                    confidence=confidence,

                    bbox=bbox,

                    block_number=int(
                        data["block_num"][index]
                    ),

                    paragraph_number=int(
                        data["par_num"][index]
                    ),

                    line_number=int(
                        data["line_num"][index]
                    )
                )

                words.append(word)

            result.words = words

            result.total_words = len(words)

            result.rejected_words = rejected_words

            result.text = self.reconstruct_text(
                words
            )

            if words:

                result.average_confidence = round(

                    sum(
                        word.confidence
                        for word in words
                    ) / len(words),

                    2
                )

                result.status = "completed"

            else:

                result.status = "no_text"

        except Exception as error:

            result.status = "failed"

            result.errors.append(
                str(error)
            )

        finally:

            result.execution_time_seconds = round(

                time.perf_counter() - start_time,

                3
            )

        return result

    def process_page(
        self,
        page: pymupdf.Page,
        decision: OCRDecision
    ) -> list[OCRResult]:

        if decision.page_number != page.number + 1:

            raise ValueError(
                "Decision OCR associee a une "
                "mauvaise page."
            )

        if not decision.requires_ocr:

            return []

        page_rect = (
            page.rect * page.derotation_matrix
        )

        if decision.mode == OCRMode.FULL_PAGE:

            return [

                self.recognize_region(

                    page=page,

                    region=page_rect,

                    mode=OCRMode.FULL_PAGE,

                    region_index=1
                )
            ]

        results = []

        if decision.mode == OCRMode.IMAGES_ONLY:

            for index, bbox in enumerate(

                decision.image_regions,

                start=1
            ):

                region = (
                    pymupdf.Rect(bbox)
                    & page_rect
                )

                result = self.recognize_region(

                    page=page,

                    region=region,

                    mode=OCRMode.IMAGES_ONLY,

                    region_index=index
                )

                results.append(result)

        return results

    def process_document(
        self,
        document: pymupdf.Document,
        decisions: list[OCRDecision]
    ) -> list[OCRResult]:

        if len(decisions) != document.page_count:

            raise ValueError(
                "Nombre de decisions OCR incorrect."
            )

        decision_map = {

            decision.page_number: decision

            for decision in decisions
        }

        expected_pages = set(
            range(1, document.page_count + 1)
        )

        if set(decision_map) != expected_pages:

            raise ValueError(
                "Decisions OCR incompletes "
                "ou dupliquees."
            )

        results = []

        for page in document:

            page_number = page.number + 1

            decision = decision_map[page_number]

            if not decision.requires_ocr:

                print(
                    f"Page {page_number:03d} "
                    "| OCR ignore"
                )

                continue

            page_results = self.process_page(

                page,

                decision
            )

            results.extend(page_results)

            for result in page_results:

                print(

                    f"Page {page_number:03d} | "

                    f"Region {result.region_index} | "

                    f"Mode: {result.mode.value} | "

                    f"Mots: {result.total_words} | "

                    f"Confiance: "
                    f"{result.average_confidence:.2f}% | "

                    f"Statut: {result.status} | "

                    f"Temps: "
                    f"{result.execution_time_seconds}s"
                )

        return results