from pathlib import Path
from collections import Counter

from PIL import Image

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)

from backend.schemas.quality import (
    QualityReport
)


class QualityValidator:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.document_metadata = document_metadata

    @staticmethod
    def validate_file(
        file_path: str | None
    ) -> bool:

        if not file_path:
            return False

        path = Path(file_path)

        return (
            path.is_file()
            and path.stat().st_size > 0
        )

    @staticmethod
    def validate_image(
        file_path: str | None
    ) -> bool:

        if not file_path:
            return False

        try:

            with Image.open(file_path) as image:
                image.verify()

            with Image.open(file_path) as image:
                image.load()

                return (
                    image.width > 0
                    and image.height > 0
                )

        except Exception:

            return False

    def validate_element(
        self,
        element: ExtractedElement,
        total_pages: int
    ) -> list[str]:

        errors = []

        prefix = element.element_id

        # 1. Identifiant du document

        if (
            element.document_id
            != self.document_metadata.document_id
        ):

            errors.append(
                f"{prefix}: document_id incorrect."
            )

        # 2. Revision documentaire

        if (
            element.revision
            != self.document_metadata.revision
        ):

            errors.append(
                f"{prefix}: revision incorrecte."
            )

        # 3. Numero de page

        if not 1 <= element.page_number <= total_pages:

            errors.append(
                f"{prefix}: numero de page invalide."
            )

        # 4. Permissions

        expected_groups = set(
            self.document_metadata.access_groups
        )

        actual_groups = set(
            element.access_groups
        )

        if (
            not actual_groups
            or actual_groups != expected_groups
        ):

            errors.append(
                f"{prefix}: permissions incoherentes."
            )

        # 5. Equipement

        if (
            element.equipment_id
            != self.document_metadata.equipment_id
        ):

            errors.append(
                f"{prefix}: equipment_id incorrect."
            )

        if (
            element.equipment_type
            != self.document_metadata.equipment_type
        ):

            errors.append(
                f"{prefix}: equipment_type incorrect."
            )

        # 6. Validation du texte

        if element.element_type == ElementType.TEXT:

            if (
                not element.content
                or not element.content.strip()
            ):

                errors.append(
                    f"{prefix}: contenu textuel vide."
                )

        # 7. Validation des tableaux

        elif element.element_type == ElementType.TABLE:

            if (
                not element.content
                or not element.content.strip()
            ):

                errors.append(
                    f"{prefix}: tableau vide."
                )

            if not self.validate_file(
                element.local_path
            ):

                errors.append(
                    f"{prefix}: fichier JSON absent."
                )

            if not self.validate_file(
                element.metadata.get("csv_path")
            ):

                errors.append(
                    f"{prefix}: fichier CSV absent."
                )

            if element.metadata.get("row_count", 0) < 2:

                errors.append(
                    f"{prefix}: nombre de lignes invalide."
                )

            if element.metadata.get("column_count", 0) < 2:

                errors.append(
                    f"{prefix}: nombre de colonnes invalide."
                )

        # 8. Validation des images et pages

        elif element.element_type in (
            ElementType.IMAGE,
            ElementType.PAGE
        ):

            if not self.validate_image(
                element.local_path
            ):

                errors.append(
                    f"{prefix}: image absente ou invalide."
                )

        return errors

    def validate_document(
        self,
        elements: list[ExtractedElement],
        total_pages: int,
        is_repaired: bool = False
    ) -> QualityReport:

        report = QualityReport(

            document_id=(
                self.document_metadata.document_id
            ),

            revision=(
                self.document_metadata.revision
            ),

            total_pages=total_pages,

            total_elements=len(elements)
        )

        # 1. Integrite du PDF

        if is_repaired:

            report.errors.append(
                "PDF repare automatiquement : "
                "verification manuelle necessaire."
            )

        if total_pages < 1:

            report.errors.append(
                "Document sans page."
            )

        if not elements:

            report.errors.append(
                "Aucun element extrait."
            )

        # 2. Statistiques par type

        counts = Counter(
            element.element_type
            for element in elements
        )

        report.total_texts = counts[ElementType.TEXT]

        report.total_tables = counts[ElementType.TABLE]

        report.total_images = counts[ElementType.IMAGE]

        report.total_rendered_pages = counts[ElementType.PAGE]

        # 3. Detection des identifiants dupliques

        identifiers = Counter(
            element.element_id
            for element in elements
        )

        for element_id, count in identifiers.items():

            if count > 1:

                report.errors.append(
                    f"Identifiant duplique : {element_id}"
                )

        # 4. Validation individuelle

        for element in elements:

            errors = self.validate_element(
                element,
                total_pages
            )

            report.errors.extend(errors)

        # 5. Verification des pages rendues

        rendered_pages = Counter(
            element.page_number
            for element in elements
            if element.element_type == ElementType.PAGE
        )

        expected_pages = set(
            range(1, total_pages + 1)
        )

        missing_pages = (
            expected_pages - set(rendered_pages)
        )

        if missing_pages:

            report.errors.append(
                f"Pages non rendues : {sorted(missing_pages)}"
            )

        for page_number, count in rendered_pages.items():

            if count != 1:

                report.errors.append(
                    f"Page {page_number} rendue "
                    f"{count} fois."
                )

        # 6. Detection des pages sans texte

        text_pages = {
            element.page_number
            for element in elements
            if element.element_type == ElementType.TEXT
        }

        pages_without_text = (
            expected_pages - text_pages
        )

        if pages_without_text:

            report.warnings.append(
                "Pages sans texte extractible : "
                f"{sorted(pages_without_text)}. "
                "OCR ou verification a prevoir."
            )

        # 7. Avertissements generaux

        if report.total_texts == 0:

            report.warnings.append(
                "Aucun bloc textuel extrait."
            )

        return report
    