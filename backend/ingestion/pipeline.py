import json
import time

from pathlib import Path

import pymupdf

from backend.config import (
    RAW_DIR,
    PROCESSED_DIR
)

from backend.core.database import (
    SessionLocal
)

from backend.schemas.ingestion import (
    DocumentMetadata
)

from backend.schemas.pipeline import (
    PipelineReport
)

from backend.ingestion.pdf_loader import (
    PDFLoader
)

from backend.ingestion.text_extractor import (
    TextExtractor
)

from backend.ingestion.table_extractor import (
    TableExtractor
)

from backend.ingestion.image_extractor import (
    ImageExtractor
)

from backend.ingestion.page_renderer import (
    PageRenderer
)

from backend.ingestion.quality_validator import (
    QualityValidator
)

from backend.repositories.document_repository import (
    DocumentRepository
)

from backend.services.storage_service import (
    StorageService
)


class IngestionPipeline:

    def __init__(self, render_dpi: int = 200):

        self.render_dpi = render_dpi

    @staticmethod
    def save_report(
        report: PipelineReport
    ) -> Path:

        document_id = StorageService.validate_segment(
            report.document_id
        )

        revision = StorageService.validate_segment(
            report.revision
        )

        output_directory = (

            PROCESSED_DIR /

            document_id /

            revision
        )

        output_directory.mkdir(
            parents=True,
            exist_ok=True
        )

        report_path = (
            output_directory / "pipeline_report.json"
        )

        with report_path.open(
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(

                report.model_dump(mode="json"),

                file,

                indent=4,

                ensure_ascii=False
            )

        return report_path

    def ingest(
        self,
        metadata: DocumentMetadata
    ) -> PipelineReport:

        start_time = time.perf_counter()

        report = PipelineReport(

            document_id=metadata.document_id,

            revision=metadata.revision,

            status="processing"
        )

        storage_service = None

        db = None

        committed = False

        commit_started = False

        try:

            print("\n" + "=" * 60)

            print(
                f"INGESTION : {metadata.document_id}"
            )

            print(
                f"Revision : {metadata.revision}"
            )

            print("=" * 60)

            # 1. Valider les chemins

            StorageService.validate_segment(
                metadata.document_id
            )

            StorageService.validate_segment(
                metadata.revision
            )

            StorageService.validate_segment(
                metadata.filename
            )

            if metadata.status != "active":

                report.status = "skipped"

                report.warnings.append(
                    "Document inactif."
                )

                return report

            # 2. Charger le PDF

            print("\n[1/8] Chargement du PDF")

            pdf_path = RAW_DIR / metadata.filename

            if pdf_path.resolve().parent != RAW_DIR.resolve():

                raise ValueError(
                    "Chemin PDF non autorise."
                )

            loader = PDFLoader(pdf_path)

            document_info = loader.get_document_info()

            report.sha256 = document_info["sha256"]

            report.total_pages = document_info["total_pages"]

            print("Pages :", report.total_pages)

            print("SHA256 :", report.sha256)

            # 3. Verifier les doublons

            print("\n[2/8] Verification des doublons")

            with SessionLocal() as check_db:

                repository = DocumentRepository(
                    check_db
                )

                existing = repository.get_document(

                    metadata.document_id,

                    metadata.revision
                )

                if existing is not None:

                    if existing.sha256 != report.sha256:

                        raise ValueError(
                            "Le contenu du document a change "
                            "sans modification de sa revision."
                        )

                    expected_metadata = {

                        "title": metadata.title,

                        "filename": metadata.filename,

                        "language": metadata.language,

                        "equipment_type": metadata.equipment_type,

                        "equipment_id": metadata.equipment_id,

                        "document_type": metadata.document_type
                    }

                    if any(
                        getattr(existing, key) != value
                        for key, value in expected_metadata.items()
                    ):

                        raise ValueError(
                            "Metadonnees modifiees pour "
                            "une revision existante."
                        )

                    if (
                        set(existing.access_groups)
                        != set(metadata.access_groups)
                    ):

                        raise ValueError(
                            "Permissions modifiees : "
                            "mise a jour controlee requise."
                        )

                    if existing.status == "completed":

                        report.status = "skipped"

                        report.database_id = str(
                            existing.id
                        )

                        report.original_storage_key = (
                            existing.storage_key
                        )

                        report.total_elements = (
                            repository.count_elements(
                                existing
                            )
                        )

                        statistics = (
                            repository.get_element_statistics(
                                existing
                            )
                        )

                        report.total_texts = statistics.get(
                            "text", 0
                        )

                        report.total_tables = statistics.get(
                            "table", 0
                        )

                        report.total_images = statistics.get(
                            "image", 0
                        )

                        report.total_rendered_pages = statistics.get(
                            "page", 0
                        )

                        print(
                            "[SKIP] Document deja ingere."
                        )

                        return report

                    raise RuntimeError(
                        "Une ingestion non finalisee "
                        "existe deja pour cette revision."
                    )

            print("[OK] Nouvelle revision a ingerer")

            # 4. Extraction multimodale

            print("\n[3/8] Extraction multimodale")

            text_extractor = TextExtractor(metadata)

            table_extractor = TableExtractor(metadata)

            image_extractor = ImageExtractor(metadata)

            page_renderer = PageRenderer(

                metadata,

                dpi=self.render_dpi
            )

            pymupdf.TOOLS.mupdf_warnings(
                reset=True
            )

            with loader.load() as document:

                is_repaired = document.is_repaired

                if is_repaired:

                    raise RuntimeError(
                        "PDF repare automatiquement. "
                        "Ingestion interrompue."
                    )

                print("\n--- TEXTES ---")

                text_elements = (
                    text_extractor.extract_document(
                        document
                    )
                )

                print("\n--- TABLEAUX ---")

                table_elements = (
                    table_extractor.extract_document(
                        document
                    )
                )

                print("\n--- IMAGES ---")

                image_elements = (
                    image_extractor.extract_document(
                        document
                    )
                )

                print("\n--- PAGES ---")

                page_elements = (
                    page_renderer.render_document(
                        document
                    )
                )

            pdf_warnings = (
                pymupdf.TOOLS.mupdf_warnings(
                    reset=True
                )
            )

            if pdf_warnings:

                report.warnings.append(
                    pdf_warnings
                )

                critical_markers = (

                    "zlib error",

                    "incorrect header check",

                    "syntax error",

                    "library error",

                    "cannot load font"
                )

                if any(
                    marker in pdf_warnings.lower()
                    for marker in critical_markers
                ):

                    raise RuntimeError(
                        "Erreur critique detectee "
                        "pendant l'extraction PDF."
                    )

            all_elements = (

                text_elements

                + table_elements

                + image_elements

                + page_elements
            )

            report.total_texts = len(text_elements)

            report.total_tables = len(table_elements)

            report.total_images = len(image_elements)

            report.total_rendered_pages = len(
                page_elements
            )

            report.total_elements = len(
                all_elements
            )

            # 5. Controle de qualite

            print("\n[4/8] Controle de qualite")

            validator = QualityValidator(
                metadata
            )

            quality_report = validator.validate_document(

                elements=all_elements,

                total_pages=report.total_pages,

                is_repaired=is_repaired
            )

            report.warnings.extend(
                quality_report.warnings
            )

            if not quality_report.is_valid:

                report.errors.extend(
                    quality_report.errors
                )

                raise RuntimeError(
                    "Controle de qualite echoue."
                )

            # Verifier que le PDF n'a pas change

            if loader.calculate_sha256() != report.sha256:

                raise RuntimeError(
                    "Le PDF a ete modifie pendant "
                    "son traitement."
                )

            print("[OK] Qualite validee")

            # 6. Stockage RustFS

            print("\n[5/8] Stockage RustFS")

            storage_service = StorageService(
                metadata
            )

            report.run_id = storage_service.run_id

            original_key = (
                storage_service.upload_original(
                    pdf_path
                )
            )

            report.original_storage_key = (
                original_key
            )

            uploaded_elements = (
                storage_service.upload_elements(
                    all_elements
                )
            )

            # 7. Stocker les rapports

            print("\n[6/8] Stockage des rapports")

            report.quality_report_key = (
                storage_service.upload_json_report(

                    filename="quality_report.json",

                    data=quality_report.to_dict()
                )
            )

            report.elements_report_key = (
                storage_service.upload_json_report(

                    filename="ingestion_elements.json",

                    data=[

                        element.model_dump(mode="json")

                        for element in uploaded_elements
                    ]
                )
            )

            storage_statistics = (
                storage_service.get_upload_statistics()
            )

            report.total_uploaded_objects = (
                storage_statistics["total_uploaded_objects"]
            )

            # 8. Persistance PostgreSQL

            print("\n[7/8] Persistance PostgreSQL")

            db = SessionLocal()

            repository = DocumentRepository(db)

            database_document = repository.create_document(

                metadata=metadata,

                sha256=report.sha256,

                storage_key=original_key,

                total_pages=report.total_pages
            )

            repository.update_status(

                database_document,

                "processing"
            )

            repository.add_elements(

                database_document,

                uploaded_elements
            )

            saved_count = repository.count_elements(
                database_document
            )

            if saved_count != report.total_elements:

                raise RuntimeError(
                    "Nombre d'elements en base incorrect."
                )

            repository.update_status(

                database_document,

                "completed"
            )

            report.database_id = str(
                database_document.id
            )

            # 9. Validation definitive

            print("\n[8/8] Validation de la transaction")

            commit_started = True

            db.commit()

            committed = True

            report.status = "completed"

            print("[OK] Ingestion terminee")

        except Exception as error:

            report.status = "failed"

            report.errors.append(
                str(error)
            )

            print(f"\n[ERROR] {error}")

            rollback_ok = True

            if db is not None and not committed:

                try:

                    db.rollback()

                    print("[OK] Rollback PostgreSQL")

                except Exception as rollback_error:

                    rollback_ok = False

                    report.errors.append(
                        f"Rollback : {rollback_error}"
                    )

            # Si le commit a echoue, son resultat peut
            # etre incertain. Ne pas supprimer les objets
            # avant verification manuelle.

            if commit_started and not committed:

                report.status = "commit_uncertain"

                report.warnings.append(
                    "Verifier PostgreSQL avant tout "
                    "nettoyage des objets RustFS."
                )

            elif (
                storage_service is not None
                and not committed
                and rollback_ok
            ):

                try:

                    storage_service.cleanup_uploaded_objects()

                except Exception as cleanup_error:

                    report.errors.append(
                        f"Nettoyage : {cleanup_error}"
                    )

            elif storage_service is not None and not committed:

                report.warnings.append(
                    "Objets conserves : "
                    "rollback non confirme."
                )

        finally:

            if db is not None:

                db.close()

            report.execution_time_seconds = round(

                time.perf_counter() - start_time,

                3
            )

            try:

                report_path = self.save_report(
                    report
                )

                print(
                    "\nRapport :", report_path
                )

            except Exception as report_error:

                report.warnings.append(
                    f"Sauvegarde du rapport : {report_error}"
                )

            print(
                "Temps d'execution :",
                report.execution_time_seconds,
                "secondes"
            )

        return report