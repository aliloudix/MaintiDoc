import re
import unicodedata

from backend.schemas.preprocessing import (
    TextCleaningResult
)


class TextCleaner:

    @staticmethod
    def normalize_unicode(text: str) -> str:

        text = unicodedata.normalize(
            "NFC",
            text
        )

        ligatures = {
            "\ufb00": "ff",
            "\ufb01": "fi",
            "\ufb02": "fl",
            "\ufb03": "ffi",
            "\ufb04": "ffl"
        }

        for original, replacement in ligatures.items():

            text = text.replace(
                original,
                replacement
            )

        return text

    @staticmethod
    def normalize_line_endings(text: str) -> str:

        return (
            text
            .replace("\r\n", "\n")
            .replace("\r", "\n")
        )

    @staticmethod
    def remove_control_characters(text: str) -> str:

        return re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]",
            "",
            text
        )

    @staticmethod
    def remove_invisible_characters(text: str) -> str:

        invisible_characters = [
            "\u200b",
            "\ufeff",
            "\u2060"
        ]

        for character in invisible_characters:

            text = text.replace(
                character,
                ""
            )

        return text

    @staticmethod
    def fix_soft_hyphens(text: str) -> str:

        # Reunir les mots coupes par un
        # trait d'union conditionnel.

        text = re.sub(
            r"\u00ad[ \t]*\n[ \t]*",
            "",
            text
        )

        return text.replace(
            "\u00ad",
            ""
        )

    @staticmethod
    def normalize_spaces(text: str) -> str:

        text = text.replace(
            "\u00a0",
            " "
        )

        text = text.replace(
            "\u202f",
            " "
        )

        text = re.sub(
            r"[ \t]+",
            " ",
            text
        )

        return text

    @staticmethod
    def normalize_lines(text: str) -> str:

        lines = [

            line.strip()

            for line in text.split("\n")
        ]

        text = "\n".join(lines)

        text = re.sub(
            r"\n{3,}",
            "\n\n",
            text
        )

        return text.strip()

    @staticmethod
    def count_words(text: str) -> int:

        return len(text.split())

    def clean(self, text: str) -> TextCleaningResult:

        if not isinstance(text, str):

            raise TypeError(
                "Le texte doit etre une chaine."
            )

        original_text = text

        operations = []

        transformations = [

            (
                "unicode_normalization",
                self.normalize_unicode
            ),

            (
                "line_endings_normalization",
                self.normalize_line_endings
            ),

            (
                "control_characters_removal",
                self.remove_control_characters
            ),

            (
                "invisible_characters_removal",
                self.remove_invisible_characters
            ),

            (
                "soft_hyphens_correction",
                self.fix_soft_hyphens
            ),

            (
                "spaces_normalization",
                self.normalize_spaces
            ),

            (
                "lines_normalization",
                self.normalize_lines
            )
        ]

        for operation_name, transformation in transformations:

            previous_text = text

            text = transformation(text)

            if text != previous_text:

                operations.append(
                    operation_name
                )

        original_length = len(original_text)

        cleaned_length = len(text)

        removed_characters = max(
            original_length - cleaned_length,
            0
        )

        reduction_ratio = (

            removed_characters / original_length

            if original_length > 0

            else 0.0
        )

        return TextCleaningResult(

            original_text=original_text,

            cleaned_text=text,

            original_length=original_length,

            cleaned_length=cleaned_length,

            original_word_count=self.count_words(
                original_text
            ),

            cleaned_word_count=self.count_words(
                text
            ),

            removed_characters=removed_characters,

            reduction_ratio=round(
                reduction_ratio,
                4
            ),

            operations=operations,

            is_empty=not bool(text.strip())
        )

    def clean_text(self, text: str) -> str:

        return self.clean(
            text
        ).cleaned_text