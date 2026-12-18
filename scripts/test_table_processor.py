import json

from backend.config import (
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
    LayoutBlock
)

from backend.preprocessing.table_processor import (
    TableProcessor
)


def load_json(path):

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def main():

    print("=" * 60)
    print("MAINTIDOC - TABLE PROCESSING")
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

    layout_report = load_json(

        prepared_directory

        / "layout_analysis.json"
    )

    tables = []

    # ==========================================
    # 1. RECUPERATION DEPUIS POSTGRESQL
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
                "Permissions incoherentes."
            )

        for element in repository.get_elements(
            document
        ):

            if element.element_type != "table":

                continue

            tables.append(

                ExtractedElement(

                    element_id=element.element_id,

                    document_id=document.document_id,

                    revision=document.revision,

                    element_type=ElementType.TABLE,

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
    # 2. VALIDATION DU RAPPORT LAYOUT
    # ==========================================

    if (
        layout_report["document_id"]
        != metadata.document_id

        or layout_report["revision"]
        != metadata.revision

        or layout_report["source_sha256"]
        != source_sha256
    ):

        raise RuntimeError(
            "Rapport Layout incompatible."
        )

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

    # ==========================================
    # 3. PREPARATION DES TABLEAUX
    # ==========================================

    processor = TableProcessor(metadata)

    prepared_tables = processor.process_tables(

        tables,

        blocks
    )

    total_rows = sum(

        table.row_count

        for table in prepared_tables
    )

    total_cells = sum(

        table.row_count * table.column_count

        for table in prepared_tables
    )

    missing_cells = sum(

        value is None

        for table in prepared_tables

        for row in table.rows

        for value in row.values
    )

    tables_with_section = sum(

        bool(table.section_title)

        for table in prepared_tables
    )

    total_warnings = sum(

        len(table.warnings)

        for table in prepared_tables
    )

    # ==========================================
    # 4. SAUVEGARDE
    # ==========================================

    report = {

        "document_id": metadata.document_id,

        "revision": metadata.revision,

        "source_sha256": source_sha256,

        "access_groups": access_groups,

        "total_tables": len(prepared_tables),

        "total_rows": total_rows,

        "total_cells": total_cells,

        "missing_cells": missing_cells,

        "tables_with_section": tables_with_section,

        "total_warnings": total_warnings,

        "tables": [

            table.model_dump(mode="json")

            for table in prepared_tables
        ]
    }

    prepared_directory.mkdir(

        parents=True,

        exist_ok=True
    )

    output_path = (

        prepared_directory

        / "prepared_tables.json"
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

    print("Tableaux :", len(prepared_tables))

    print("Lignes :", total_rows)

    print("Cellules :", total_cells)

    print("Cellules manquantes :", missing_cells)

    print("Tableaux avec section :", tables_with_section)

    print("Warnings :", total_warnings)

    if prepared_tables:

        print("\nEXEMPLE MARKDOWN\n")

        print(
            prepared_tables[0].markdown
        )

        print("\nEXEMPLE SEMANTIQUE\n")

        print(
            prepared_tables[0].semantic_text
        )

    else:

        print(
            "[WARNING] Aucun tableau disponible."
        )

    print("\nRapport :", output_path)

    print("\n[OK] Preparation des tableaux terminee")


if __name__ == "__main__":

    main()