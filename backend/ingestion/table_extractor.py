import csv
import json
import re

from pathlib import Path

import pymupdf

from backend.config import TABLES_DIR

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)

from backend.ingestion.metadata_builder import (
    MetadataBuilder
)


class TableExtractor:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.document_metadata = document_metadata

        self.metadata_builder = MetadataBuilder(
            document_metadata
        )

        self.output_directory = (
            TABLES_DIR /
            document_metadata.document_id /
            document_metadata.revision
        )

        self.output_directory.mkdir(
            parents=True,
            exist_ok=True
        )

    @staticmethod
    def clean_cell(value) -> str:

        if value is None:
            return ""

        value = str(value)

        value = re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]",
            "",
            value
        )

        value = re.sub(r"\s+", " ", value)

        return value.strip()

    def normalize_rows(
        self,
        raw_rows: list
    ) -> list[list[str]]:

        rows = [
            [
                self.clean_cell(cell)
                for cell in row
            ]
            for row in raw_rows
        ]

        rows = [
            row for row in rows
            if any(row)
        ]

        if not rows:
            return []

        column_count = max(
            len(row) for row in rows
        )

        return [
            row + [""] * (column_count - len(row))
            for row in rows
        ]

    @staticmethod
    def to_markdown(
        rows: list[list[str]]
    ) -> str:

        if not rows:
            return ""

        def escape_cell(cell):

            return cell.replace("|", r"\|")

        headers = [
            escape_cell(cell)
            for cell in rows[0]
        ]

        markdown = [
            "| " + " | ".join(headers) + " |",

            "| " + " | ".join(
                ["---"] * len(headers)
            ) + " |"
        ]

        for row in rows[1:]:

            markdown.append(
                "| " +
                " | ".join(
                    escape_cell(cell)
                    for cell in row
                ) +
                " |"
            )

        return "\n".join(markdown)

    @staticmethod
    def save_csv(
        rows: list[list[str]],
        output_path: Path
    ):

        with output_path.open(
            "w",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            writer = csv.writer(file)

            writer.writerows(rows)

    @staticmethod
    def save_json(
        data: dict,
        output_path: Path
    ):

        with output_path.open(
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=4
            )

    def extract_page(
        self,
        page: pymupdf.Page
    ) -> list[ExtractedElement]:

        elements = []

        page_number = page.number + 1

        finder = page.find_tables()

        element_index = 0

        for table in finder.tables:

            raw_rows = table.extract()

            rows = self.normalize_rows(
                raw_rows
            )

            if len(rows) < 2:
                continue

            if len(rows[0]) < 2:
                continue

            element_index += 1

            filename = (
                f"page_{page_number:03d}_"
                f"table_{element_index:03d}"
            )

            csv_path = (
                self.output_directory /
                f"{filename}.csv"
            )

            json_path = (
                self.output_directory /
                f"{filename}.json"
            )

            markdown = self.to_markdown(rows)

            bbox = [
                float(value)
                for value in table.bbox
            ]

            table_data = {

                "document_id":
                    self.document_metadata.document_id,

                "revision":
                    self.document_metadata.revision,

                "page_number":
                    page_number,

                "table_index":
                    element_index,

                "row_count":
                    len(rows),

                "column_count":
                    len(rows[0]),

                "headers":
                    rows[0],

                "rows":
                    rows[1:],

                "bbox":
                    bbox,

                "access_groups":
                    self.document_metadata.access_groups
            }

            self.save_csv(
                rows,
                csv_path
            )

            self.save_json(
                table_data,
                json_path
            )

            element = self.metadata_builder.build(

                element_type=ElementType.TABLE,

                page_number=page_number,

                element_index=element_index,

                content=markdown,

                local_path=str(json_path),

                bbox=bbox,

                metadata={

                    "extraction_method":
                        "pymupdf_find_tables",

                    "row_count":
                        len(rows),

                    "data_row_count":
                        len(rows) - 1,

                    "column_count":
                        len(rows[0]),

                    "headers":
                        rows[0],

                    "rows":
                        rows[1:],

                    "csv_path":
                        str(csv_path),

                    "json_path":
                        str(json_path)
                }
            )

            elements.append(element)

        return elements

    def extract_document(
        self,
        document: pymupdf.Document
    ) -> list[ExtractedElement]:

        all_elements = []

        for page in document:

            page_elements = self.extract_page(
                page
            )

            all_elements.extend(
                page_elements
            )

            print(
                f"Page {page.number + 1:02d} : "
                f"{len(page_elements)} tableaux"
            )

        return all_elements