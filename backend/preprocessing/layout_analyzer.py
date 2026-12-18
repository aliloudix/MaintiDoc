import math
import re
import unicodedata

from collections import defaultdict

from backend.config import (
    LAYOUT_HEADER_RATIO,
    LAYOUT_FOOTER_RATIO,
    LAYOUT_REPEAT_RATIO,
    LAYOUT_MIN_REPEAT_PAGES
)

from backend.schemas.preprocessing import (
    LayoutType,
    LayoutBlock
)


class LayoutAnalyzer:

    def __init__(self):

        self.header_ratio = LAYOUT_HEADER_RATIO

        self.footer_ratio = LAYOUT_FOOTER_RATIO

        self.repeat_ratio = LAYOUT_REPEAT_RATIO

        self.min_repeat_pages = LAYOUT_MIN_REPEAT_PAGES

        if not 0 < self.header_ratio < 0.5:
            raise ValueError("Header ratio invalide.")

        if not 0 < self.footer_ratio < 0.5:
            raise ValueError("Footer ratio invalide.")

        if not 0 < self.repeat_ratio <= 1:
            raise ValueError("Repeat ratio invalide.")

        if self.min_repeat_pages < 2:
            raise ValueError("Minimum de repetition invalide.")

    @staticmethod
    def normalize_signature(text: str) -> str:

        text = unicodedata.normalize(
            "NFC",
            text
        ).casefold()

        # Neutraliser uniquement les numeros de page.

        text = re.sub(
            r"\bpage\s+\d+(?:\s*[/\-]\s*\d+)?\b",
            "page <number>",
            text
        )

        # Cas d'un numero de page seul.

        if re.fullmatch(r"\s*\d+\s*", text):

            text = "<page_number>"

        text = re.sub(
            r"\s+",
            " ",
            text
        )

        return text.strip()

    def get_spatial_zone(
        self,
        block: LayoutBlock,
        page_bounds: list[float]
    ) -> str:

        if block.bbox is None:

            return "unknown"

        _, y0, _, y1 = block.bbox

        _, page_y0, _, page_y1 = page_bounds

        page_height = page_y1 - page_y0

        if page_height <= 0:

            raise ValueError("Hauteur de page invalide.")

        relative_top = (
            y0 - page_y0
        ) / page_height

        relative_bottom = (
            y1 - page_y0
        ) / page_height

        if relative_bottom <= self.header_ratio:

            return "top"

        if relative_top >= 1 - self.footer_ratio:

            return "bottom"

        return "middle"

    @staticmethod
    def is_caption(text: str) -> bool:

        pattern = (
            r"^(?:fig(?:ure)?\.?|tableau|table)"
            r"\s*[-:]?\s*\d+"
            r"(?:[.\-]\d+)*"
            r"(?:\s|[:.\-–—]|$)"
        )

        return bool(
            re.match(
                pattern,
                text.strip(),
                flags=re.IGNORECASE
            )
        )

    @staticmethod
    def detect_heading_level(
        text: str
    ) -> int | None:

        text = text.strip()

        if not text:

            return None

        # Eviter de classer les paragraphes
        # et les longs blocs comme titres.

        if len(text) > 150:

            return None

        if "\n" in text:

            return None

        if len(text.split()) > 18:

            return None

        if text.endswith((".", "?", "!", ";")):

            return None

        # Titres numerotes : 1. / 1.2 / 1.2.3

        numbered_heading = re.match(

            r"^(\d+(?:\.\d+)*)(?:[.)])?\s+"
            r"[^\W\d_]",

            text,

            flags=re.UNICODE
        )

        if numbered_heading:

            numbering = numbered_heading.group(1)

            return min(
                len(numbering.split(".")),
                6
            )

        # Titres explicites.

        if re.match(

            r"^(chapitre|section|annexe)\s+"
            r"[A-Z0-9]+(?:\s|[:.\-–—]|$)",

            text,

            flags=re.IGNORECASE
        ):

            return 1

        # Titres courts en majuscules.

        letters = [

            character

            for character in text

            if character.isalpha()
        ]

        if letters and len(text.split()) >= 2:

            uppercase_ratio = sum(

                character.isupper()

                for character in letters

            ) / len(letters)

            if uppercase_ratio >= 0.90:

                return 1

        return None

    def find_repeated_blocks(
        self,
        blocks: list[LayoutBlock],
        page_bounds: dict[int, list[float]]
    ) -> set[tuple[str, str]]:

        occurrences = defaultdict(set)

        for block in blocks:

            # Les textes OCR des figures ne sont
            # pas utilises pour detecter les marges.

            if block.source_type != "native_text":

                continue

            zone = self.get_spatial_zone(

                block,

                page_bounds[block.page_number]
            )

            if zone not in {"top", "bottom"}:

                continue

            signature = self.normalize_signature(
                block.text
            )

            if not signature:

                continue

            occurrences[
                (zone, signature)
            ].add(block.page_number)

        total_pages = len(page_bounds)

        minimum_occurrences = max(

            self.min_repeat_pages,

            math.ceil(
                total_pages * self.repeat_ratio
            )
        )

        return {

            key

            for key, pages in occurrences.items()

            if len(pages) >= minimum_occurrences
        }

    def classify_block(
        self,
        block: LayoutBlock,
        page_bounds: list[float],
        repeated_signatures: set[tuple[str, str]]
    ) -> LayoutBlock:

        result = block.model_copy(deep=True)

        result.layout_type = LayoutType.BODY

        result.include_in_chunking = True

        result.repeated = False

        result.heading_level = None

        result.section_title = None

        result.classification_reason = (
            "Contenu principal."
        )

        # Ne pas utiliser les textes OCR comme
        # titres structurels sans validation.

        if block.source_type != "native_text":

            result.classification_reason = (
                "Contenu OCR conserve."
            )

            return result

        zone = self.get_spatial_zone(
            block,
            page_bounds
        )

        signature = self.normalize_signature(
            block.text
        )

        if (zone, signature) in repeated_signatures:

            if zone == "top":

                result.layout_type = LayoutType.HEADER

            elif zone == "bottom":

                result.layout_type = LayoutType.FOOTER

            result.repeated = True

            result.include_in_chunking = False

            result.classification_reason = (
                "Bloc repetitif dans une marge."
            )

            return result

        if self.is_caption(block.text):

            result.layout_type = LayoutType.CAPTION

            result.classification_reason = (
                "Reference de figure ou tableau."
            )

            return result

        heading_level = self.detect_heading_level(
            block.text
        )

        if heading_level is not None:

            result.layout_type = LayoutType.HEADING

            result.heading_level = heading_level

            result.classification_reason = (
                "Structure textuelle de titre."
            )

        return result

    def analyze_document(
        self,
        blocks: list[LayoutBlock],
        page_bounds: dict[int, list[float]]
    ) -> list[LayoutBlock]:

        if not blocks:

            return []

        document_keys = {

            (block.document_id, block.revision)

            for block in blocks
        }

        if len(document_keys) != 1:

            raise ValueError(
                "Les blocs doivent appartenir "
                "au meme document et a la meme revision."
            )

        if any(
            block.page_number not in page_bounds
            for block in blocks
        ):

            raise ValueError(
                "Dimensions de page manquantes."
            )

        repeated_signatures = (
            self.find_repeated_blocks(
                blocks,
                page_bounds
            )
        )

        sorted_blocks = sorted(

            blocks,

            key=lambda block: (

                block.page_number,

                block.bbox[1]
                if block.bbox else float("inf"),

                block.bbox[0]
                if block.bbox else float("inf")
            )
        )

        results = []

        current_section = None

        for block in sorted_blocks:

            classified = self.classify_block(

                block,

                page_bounds[block.page_number],

                repeated_signatures
            )

            if classified.layout_type == LayoutType.HEADING:

                current_section = classified.text

            if classified.include_in_chunking:

                classified.section_title = current_section

            results.append(classified)

        return results