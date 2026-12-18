from collections import Counter

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)

from backend.schemas.preprocessing import (
    LayoutBlock,
    LayoutType,
    PreparedTable,
    PreparedTableRow
)

from backend.preprocessing.text_cleaner import (
    TextCleaner
)


class TableProcessor:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.document_metadata = document_metadata

        self.cleaner = TextCleaner()

    def clean_cell(
        self,
        value
    ) -> str | None:

        if value is None:

            return None

        text = self.cleaner.clean_text(
            str(value)
        )

        return text if text else None

    def normalize_headers(
        self,
        headers: list
    ) -> list[str]:

        normalized = []

        used_headers = set()

        for index, header in enumerate(
            headers,
            start=1
        ):

            cleaned = self.clean_cell(header)

            base_name = (
                cleaned or f"Colonne_{index}"
            )

            candidate = base_name

            suffix = 2

            while candidate.casefold() in used_headers:

                candidate = (
                    f"{base_name}_{suffix}"
                )

                suffix += 1

            used_headers.add(
                candidate.casefold()
            )

            normalized.append(candidate)

        return normalized

    def normalize_row(
        self,
        row: list,
        column_count: int
    ) -> list[str | None]:

        if len(row) > column_count:

            raise ValueError(
                "La ligne contient plus de valeurs "
                "que le nombre de colonnes."
            )

        values = [

            self.clean_cell(value)

            for value in row
        ]

        while len(values) < column_count:

            values.append(None)

        return values

    @staticmethod
    def linearize_row(
        headers: list[str],
        values: list[str | None]
    ) -> str:

        parts = []

        for header, value in zip(
            headers,
            values
        ):

            if value is not None:

                parts.append(
                    f"{header} : {value}"
                )

        return " ; ".join(parts)

    @staticmethod
    def escape_markdown(
        value: str | None
    ) -> str:

        if value is None:

            return ""

        return (

            value

            .replace("\\", "\\\\")

            .replace("|", "\\|")

            .replace("\n", " ")
        )

    def build_markdown(
        self,
        headers: list[str],
        rows: list[PreparedTableRow]
    ) -> str:

        header_line = (

            "| "

            + " | ".join(
                self.escape_markdown(header)
                for header in headers
            )

            + " |"
        )

        separator = (

            "| "

            + " | ".join(
                "---" for _ in headers
            )

            + " |"
        )

        lines = [
            header_line,
            separator
        ]

        for row in rows:

            line = (

                "| "

                + " | ".join(
                    self.escape_markdown(value)
                    for value in row.values
                )

                + " |"
            )

            lines.append(line)

        return "\n".join(lines)

    @staticmethod
    def find_section(
        table: ExtractedElement,
        blocks: list[LayoutBlock]
    ) -> LayoutBlock | None:

        candidates = []

        for block in blocks:

            if block.layout_type != LayoutType.HEADING:

                continue

            if not block.include_in_chunking:

                continue

            if (
                block.document_id != table.document_id
                or block.revision != table.revision
            ):

                continue

            if set(block.access_groups) != set(
                table.access_groups
            ):

                continue

            if block.page_number < table.page_number:

                candidates.append(block)

            elif (
                block.page_number == table.page_number
                and block.bbox
                and table.bbox
                and block.bbox[3] <= table.bbox[1]
            ):

                candidates.append(block)

        if not candidates:

            return None

        return max(

            candidates,

            key=lambda block: (

                block.page_number,

                block.bbox[1]
                if block.bbox else 0
            )
        )

    def validate_table(
        self,
        table: ExtractedElement
    ):

        if table.element_type != ElementType.TABLE:

            raise ValueError(
                "L'element n'est pas un tableau."
            )

        if (
            table.document_id
            != self.document_metadata.document_id

            or table.revision
            != self.document_metadata.revision
        ):

            raise ValueError(
                "Document ou revision incompatible."
            )

        if set(table.access_groups) != set(
            self.document_metadata.access_groups
        ):

            raise ValueError(
                "Permissions incompatibles."
            )

        if not table.storage_key:

            raise ValueError(
                "Reference de stockage absente."
            )

    def process_table(
        self,
        table: ExtractedElement,
        blocks: list[LayoutBlock]
    ) -> PreparedTable:

        self.validate_table(table)

        warnings = []

        raw_headers = table.metadata.get(
            "headers"
        )

        raw_rows = table.metadata.get(
            "rows"
        )

        if not isinstance(raw_headers, list) or not raw_headers:

            raise ValueError(
                f"En-tetes absents : {table.element_id}"
            )

        if not isinstance(raw_rows, list) or not raw_rows:

            raise ValueError(
                f"Lignes absentes : {table.element_id}"
            )

        headers = self.normalize_headers(
            raw_headers
        )

        column_count = len(headers)

        # Le TableExtractor precedent conserve
        # la ligne d'en-tete dans metadata["rows"].
        # Verifier cette convention avant de la retirer.

        first_row = raw_rows[0]

        if not isinstance(first_row, list):

            raise ValueError(
                "Format de ligne invalide."
            )

        normalized_first_row = [

            self.clean_cell(value)

            for value in first_row
        ]

        normalized_raw_headers = [

            self.clean_cell(value)

            for value in raw_headers
        ]

        if normalized_first_row == normalized_raw_headers:

            data_rows = raw_rows[1:]

        else:

            data_rows = raw_rows

            warnings.append(
                "La premiere ligne ne correspond pas "
                "aux en-tetes : aucune ligne retiree."
            )

        prepared_rows = []

        seen_rows = Counter()

        for row_index, raw_row in enumerate(
            data_rows,
            start=1
        ):

            if not isinstance(raw_row, list):

                raise ValueError(
                    f"Ligne invalide : {row_index}"
                )

            values = self.normalize_row(

                raw_row,

                column_count
            )

            if all(
                value is None
                for value in values
            ):

                warnings.append(
                    f"Ligne vide ignoree : {row_index}"
                )

                continue

            signature = tuple(values)

            seen_rows[signature] += 1

            if seen_rows[signature] > 1:

                warnings.append(
                    f"Ligne potentiellement dupliquee : "
                    f"{row_index}"
                )

            structured_data = dict(
                zip(headers, values)
            )

            semantic_text = self.linearize_row(

                headers,

                values
            )

            prepared_rows.append(

                PreparedTableRow(

                    row_index=row_index,

                    values=values,

                    structured_data=structured_data,

                    semantic_text=semantic_text
                )
            )

        if not prepared_rows:

            raise ValueError(
                f"Tableau sans donnees exploitables : "
                f"{table.element_id}"
            )

        section = self.find_section(

            table,

            blocks
        )

        context_parts = [

            f"Document : "
            f"{self.document_metadata.title}",

            f"Equipement : {table.equipment_type}",

            f"Page : {table.page_number}"
        ]

        if section:

            context_parts.append(
                f"Section : {section.text}"
            )

        context_parts.append(
            "Colonnes : " + ", ".join(headers)
        )

        for row in prepared_rows:

            context_parts.append(
                f"Ligne {row.row_index} : "
                f"{row.semantic_text}"
            )

        return PreparedTable(

            element_id=table.element_id,

            document_id=table.document_id,

            revision=table.revision,

            page_number=table.page_number,

            equipment_type=table.equipment_type,

            equipment_id=table.equipment_id,

            bbox=table.bbox,

            storage_key=table.storage_key,

            headers=headers,

            rows=prepared_rows,

            row_count=len(prepared_rows),

            column_count=column_count,

            markdown=self.build_markdown(
                headers,
                prepared_rows
            ),

            semantic_text="\n".join(
                context_parts
            ),

            section_title=(
                section.text if section else None
            ),

            section_source_id=(
                section.source_id if section else None
            ),

            access_groups=list(
                table.access_groups
            ),

            warnings=warnings,

            metadata={

                "processing_method":
                    "row_based_linearization",

                "original_row_count":
                    len(raw_rows),

                "original_headers":
                    raw_headers,

                "json_storage_key":
                    table.metadata.get(
                        "json_storage_key"
                    ),

                "csv_storage_key":
                    table.metadata.get(
                        "csv_storage_key"
                    )
            }
        )

    def process_tables(
        self,
        tables: list[ExtractedElement],
        blocks: list[LayoutBlock]
    ) -> list[PreparedTable]:

        results = []

        for table in tables:

            prepared = self.process_table(

                table,

                blocks
            )

            results.append(prepared)

            print(

                f"Page {prepared.page_number:03d} | "

                f"Tableau : {prepared.element_id} | "

                f"Lignes : {prepared.row_count} | "

                f"Colonnes : {prepared.column_count} | "

                f"Warnings : {len(prepared.warnings)}"
            )

        return results