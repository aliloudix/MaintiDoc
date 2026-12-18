import json
import time

from collections import Counter
from contextlib import contextmanager

from backend.config import (
    RAW_DIR,
    OCR_DIR,
    PREPARED_DIR,
    CHUNKS_DIR
)

from backend.core.database import SessionLocal

from backend.repositories.document_repository import (
    DocumentRepository
)

from backend.repositories.chunk_repository import (
    ChunkRepository
)

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)

from backend.schemas.preprocessing import (
    PreparationReport,
    LayoutBlock
)

from backend.ingestion.pdf_loader import PDFLoader

from backend.preprocessing.ocr_detector import OCRDetector

from backend.preprocessing.ocr_service import OCRService

from backend.preprocessing.text_cleaner import TextCleaner

from backend.preprocessing.layout_analyzer import LayoutAnalyzer

from backend.preprocessing.caption_matcher import CaptionMatcher

from backend.preprocessing.table_processor import TableProcessor

from backend.preprocessing.chunker import MultimodalChunker

from backend.preprocessing.metadata_enricher import MetadataEnricher

from backend.preprocessing.quality_validator import (
    PreparationQualityValidator
)


class DataPreparationPipeline:

    # ==========================================
    # GESTION DES RAPPORTS
    # ==========================================

    @staticmethod
    def save_json(path, data):

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temporary_path = path.with_suffix(".json.tmp")

        with open(
            temporary_path,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=4
            )

        temporary_path.replace(path)

    # ==========================================
    # MESURE DU TEMPS PAR ETAPE
    # ==========================================

    @contextmanager
    def stage(self, report, stage_name):

        report.current_stage = stage_name

        print(f"\n[START] {stage_name}")

        start_time = time.perf_counter()

        try:

            yield

        except Exception:

            print(f"[FAILED] {stage_name}")

            raise

        else:

            print(f"[OK] {stage_name}")

        finally:

            duration = (
                time.perf_counter() - start_time
            )

            report.stage_durations[stage_name] = round(
                duration,
                3
            )

            print(f"Duration : {duration:.2f}s")

    # ==========================================
    # CONVERSION DES ELEMENTS POSTGRESQL
    # ==========================================

    @staticmethod
    def convert_element(element, metadata):

        return ExtractedElement(

            element_id=element.element_id,

            document_id=metadata.document_id,

            revision=metadata.revision,

            element_type=ElementType(
                element.element_type
            ),

            page_number=element.page_number,

            element_index=element.element_index,

            content=element.content,

            storage_key=element.storage_key,

            bbox=element.bbox,

            equipment_type=metadata.equipment_type,

            equipment_id=metadata.equipment_id,

            access_groups=list(element.access_groups),

            metadata=dict(
                element.element_metadata or {}
            )
        )

    # ==========================================
    # PIPELINE PRINCIPAL
    # ==========================================

    def prepare(
        self,
        metadata: DocumentMetadata
    ) -> PreparationReport:

        start_time = time.perf_counter()

        report = PreparationReport(

            document_id=metadata.document_id,

            revision=metadata.revision,

            status="processing"
        )

        # Validation des chemins locaux.

        for segment in (
            metadata.document_id,
            metadata.revision,
            metadata.filename
        ):

            if (
                not segment
                or segment in {".", ".."}
                or "/" in segment
                or "\\" in segment
                or ":" in segment
            ):

                raise ValueError(
                    "Segment de chemin invalide."
                )

        document_id = metadata.document_id

        revision = metadata.revision

        ocr_output = OCR_DIR / document_id / revision

        prepared_output = (
            PREPARED_DIR / document_id / revision
        )

        chunks_output = (
            CHUNKS_DIR / document_id / revision
        )

        db = SessionLocal()

        commit_attempted = False
        commit_confirmed = False

        try:

            # ==========================================
            # 1. VALIDATION DU DOCUMENT
            # ==========================================

            with self.stage(
                report,
                "document_validation"
            ):

                document_repository = DocumentRepository(db)

                chunk_repository = ChunkRepository(db)

                document = document_repository.get_document(
                    document_id,
                    revision
                )

                if document is None:

                    raise RuntimeError(
                        "Document absent de PostgreSQL."
                    )

                if document.status != "completed":

                    raise RuntimeError(
                        "Ingestion non finalisee."
                    )

                if metadata.status != "active":

                    raise RuntimeError(
                        "Document inactif."
                    )

                if set(document.access_groups) != set(
                    metadata.access_groups
                ):

                    raise RuntimeError(
                        "Droits documentaires incoherents."
                    )

                for field in (
                    "title",
                    "filename",
                    "language",
                    "equipment_type",
                    "equipment_id",
                    "document_type"
                ):

                    if getattr(document, field) != getattr(
                        metadata,
                        field
                    ):

                        raise RuntimeError(
                            f"Metadonnee incoherente : {field}"
                        )

                pdf_path = (
                    RAW_DIR / metadata.filename
                ).resolve()

                if not pdf_path.is_relative_to(
                    RAW_DIR.resolve()
                ):

                    raise RuntimeError(
                        "Chemin PDF non autorise."
                    )

                loader = PDFLoader(pdf_path)

                document_info = loader.get_document_info()

                if (
                    document_info["sha256"]
                    != document.sha256
                ):

                    raise RuntimeError(
                        "Le PDF local ne correspond pas "
                        "au document ingere."
                    )

                report.source_sha256 = document.sha256

                report.total_pages = document.total_pages

                database_elements = (
                    document_repository.get_elements(document)
                )

                if not database_elements:

                    raise RuntimeError(
                        "Aucun element documentaire."
                    )

                elements = [

                    self.convert_element(
                        element,
                        metadata
                    )

                    for element in database_elements
                ]

                for element in elements:

                    if set(element.access_groups) != set(
                        metadata.access_groups
                    ):

                        raise RuntimeError(
                            "Droits d'un element incoherents."
                        )

                text_elements = [

                    element for element in elements

                    if element.element_type == ElementType.TEXT
                ]

                image_elements = [

                    element for element in elements

                    if element.element_type == ElementType.IMAGE
                ]

                table_elements = [

                    element for element in elements

                    if element.element_type == ElementType.TABLE
                ]

            # ==========================================
            # 2. DETECTION ET EXTRACTION OCR
            # ==========================================

            with loader.load() as pdf:

                if pdf.is_repaired:

                    raise RuntimeError(
                        "Le PDF necessite une reparation."
                    )

                if len(pdf) != report.total_pages:

                    raise RuntimeError(
                        "Nombre de pages incoherent."
                    )

                with self.stage(
                    report,
                    "ocr_detection"
                ):

                    detector = OCRDetector()

                    decisions = detector.analyze_document(
                        pdf
                    )

                    report.pages_requiring_ocr = sum(

                        decision.requires_ocr

                        for decision in decisions
                    )

                with self.stage(
                    report,
                    "ocr_extraction"
                ):

                    if report.pages_requiring_ocr:

                        ocr_service = OCRService(metadata)

                        ocr_results = (
                            ocr_service.process_document(
                                pdf,
                                decisions
                            )
                        )

                    else:

                        ocr_results = []

                    report.total_ocr_regions = len(
                        ocr_results
                    )

                    report.completed_ocr_regions = sum(

                        result.status == "completed"

                        for result in ocr_results
                    )

                    report.failed_ocr_regions = sum(

                        result.status == "failed"

                        for result in ocr_results
                    )

                    ocr_report = {

                        "document_id": document_id,

                        "revision": revision,

                        "source_sha256": report.source_sha256,

                        "access_groups": metadata.access_groups,

                        "total_pages": report.total_pages,

                        "total_regions": len(ocr_results),

                        "completed_regions": (
                            report.completed_ocr_regions
                        ),

                        "failed_regions": (
                            report.failed_ocr_regions
                        ),

                        "results": [

                            result.model_dump(mode="json")

                            for result in ocr_results
                        ]
                    }

                    self.save_json(

                        ocr_output / "ocr_results.json",

                        ocr_report
                    )

                    if report.failed_ocr_regions:

                        raise RuntimeError(
                            "Des regions OCR ont echoue."
                        )

                # ==========================================
                # 3. NETTOYAGE TEXTUEL
                # ==========================================

                with self.stage(
                    report,
                    "text_cleaning"
                ):

                    cleaner = TextCleaner()

                    layout_blocks = []

                    for element in text_elements:

                        cleaned = cleaner.clean_text(
                            element.content or ""
                        )

                        if not cleaned.strip():

                            continue

                        layout_blocks.append(

                            LayoutBlock(

                                source_id=element.element_id,

                                document_id=document_id,

                                revision=revision,

                                page_number=element.page_number,

                                text=cleaned,

                                bbox=element.bbox,

                                source_type="native_text",

                                access_groups=list(
                                    element.access_groups
                                ),

                                metadata=dict(element.metadata)
                            )
                        )

                    report.total_native_texts = len(
                        layout_blocks
                    )

                    for result in ocr_results:

                        if result.status != "completed":

                            continue

                        cleaned = cleaner.clean_text(
                            result.text
                        )

                        if not cleaned.strip():

                            continue

                        source_id = (

                            f"{document_id}:{revision}:"

                            f"P{result.page_number:03d}:"

                            f"OCR:{result.region_index:03d}"
                        )

                        layout_blocks.append(

                            LayoutBlock(

                                source_id=source_id,

                                document_id=document_id,

                                revision=revision,

                                page_number=result.page_number,

                                text=cleaned,

                                bbox=result.bbox,

                                source_type="ocr_text",

                                access_groups=list(
                                    metadata.access_groups
                                ),

                                metadata={

                                    "extraction_method": (
                                        "tesseract"
                                    ),

                                    "average_confidence": (
                                        result.average_confidence
                                    )
                                }
                            )
                        )

                        report.total_ocr_texts += 1

                # ==========================================
                # 4. ANALYSE DE LA STRUCTURE
                # ==========================================

                with self.stage(
                    report,
                    "layout_analysis"
                ):

                    page_bounds = {

                        page.number + 1: list(
                            page.rect
                            * page.derotation_matrix
                        )

                        for page in pdf
                    }

                    analyzer = LayoutAnalyzer()

                    analyzed_blocks = (
                        analyzer.analyze_document(
                            layout_blocks,
                            page_bounds
                        )
                    )

                    report.total_layout_blocks = len(
                        analyzed_blocks
                    )

                    report.excluded_layout_blocks = sum(

                        not block.include_in_chunking

                        for block in analyzed_blocks
                    )

            # ==========================================
            # 5. ENRICHISSEMENT DES IMAGES
            # ==========================================

            with self.stage(
                report,
                "image_enrichment"
            ):

                matcher = CaptionMatcher(metadata)

                enriched_images = matcher.enrich_images(

                    image_elements,

                    analyzed_blocks,

                    ocr_results
                )

                report.total_images = len(
                    enriched_images
                )

                report.matched_images = sum(

                    bool(image.caption_source_id)

                    for image in enriched_images
                )

            # ==========================================
            # 6. PREPARATION DES TABLEAUX
            # ==========================================

            with self.stage(
                report,
                "table_preparation"
            ):

                processor = TableProcessor(metadata)

                prepared_tables = processor.process_tables(

                    table_elements,

                    analyzed_blocks
                )

                report.total_tables = len(
                    prepared_tables
                )

                report.total_table_rows = sum(

                    table.row_count

                    for table in prepared_tables
                )

            # ==========================================
            # 7. CHUNKING MULTIMODAL
            # ==========================================

            with self.stage(
                report,
                "multimodal_chunking"
            ):

                chunker = MultimodalChunker(metadata)

                chunks = chunker.chunk_document(

                    analyzed_blocks,

                    prepared_tables,

                    enriched_images
                )

                if not chunks:

                    raise RuntimeError(
                        "Aucun chunk genere."
                    )

                report.total_chunks = len(chunks)

                statistics = Counter(

                    chunk.chunk_type.value

                    for chunk in chunks
                )

                report.text_chunks = statistics.get(
                    "text", 0
                )

                report.table_chunks = statistics.get(
                    "table", 0
                )

                report.image_chunks = statistics.get(
                    "image", 0
                )

                token_counts = [

                    chunk.token_count

                    for chunk in chunks
                ]

                report.total_tokens = sum(token_counts)

                report.min_tokens = min(token_counts)

                report.max_tokens = max(token_counts)

                report.average_tokens = round(

                    report.total_tokens / len(chunks),

                    2
                )

            # ==========================================
            # 8. ENRICHISSEMENT DES METADONNEES
            # ==========================================

            with self.stage(
                report,
                "metadata_enrichment"
            ):

                enricher = MetadataEnricher(

                    document_metadata=metadata,

                    source_sha256=document.sha256,

                    original_storage_key=document.storage_key,

                    total_pages=document.total_pages
                )

                enricher.register_database_elements(
                    database_elements
                )

                enricher.register_ocr_results(
                    ocr_report
                )

                enriched_chunks = enricher.enrich_chunks(
                    chunks
                )

            # ==========================================
            # 9. VALIDATION FINALE
            # ==========================================

            with self.stage(
                report,
                "quality_validation"
            ):

                validator = PreparationQualityValidator(

                    document_metadata=metadata,

                    source_sha256=document.sha256,

                    total_pages=document.total_pages,

                    tokenizer=chunker.tokenizer
                )

                quality_report = validator.validate(
                    enriched_chunks
                )

                self.save_json(

                    prepared_output
                    / "preparation_quality_report.json",

                    quality_report
                )

                report.warnings.extend(
                    quality_report["warnings"]
                )

                if not quality_report["is_valid"]:

                    report.errors.extend(
                        quality_report["errors"]
                    )

                    raise RuntimeError(
                        "Validation des chunks echouee."
                    )

                if loader.calculate_sha256() != document.sha256:

                    raise RuntimeError(
                        "PDF modifie pendant la preparation."
                    )

            # ==========================================
            # 10. SAUVEGARDE DES RESULTATS
            # ==========================================

            with self.stage(
                report,
                "artifact_generation"
            ):

                common_metadata = {

                    "document_id": document_id,

                    "revision": revision,

                    "source_sha256": document.sha256,

                    "access_groups": metadata.access_groups
                }

                self.save_json(

                    prepared_output / "layout_analysis.json",

                    {

                        **common_metadata,

                        "total_pages": report.total_pages,

                        "blocks": [

                            block.model_dump(mode="json")

                            for block in analyzed_blocks
                        ]
                    }
                )

                self.save_json(

                    prepared_output / "enriched_images.json",

                    {

                        **common_metadata,

                        "total_images": len(enriched_images),

                        "images": [

                            image.model_dump(mode="json")

                            for image in enriched_images
                        ]
                    }
                )

                self.save_json(

                    prepared_output / "prepared_tables.json",

                    {

                        **common_metadata,

                        "total_tables": len(prepared_tables),

                        "tables": [

                            table.model_dump(mode="json")

                            for table in prepared_tables
                        ]
                    }
                )

                self.save_json(

                    chunks_output / "chunks.json",

                    {

                        **common_metadata,

                        "total_chunks": len(chunks),

                        "chunks": [

                            chunk.model_dump(mode="json")

                            for chunk in chunks
                        ]
                    }
                )

                self.save_json(

                    chunks_output / "enriched_chunks.json",

                    {

                        **common_metadata,

                        "total_chunks": len(enriched_chunks),

                        "statistics": dict(statistics),

                        "chunks": [

                            chunk.model_dump(mode="json")

                            for chunk in enriched_chunks
                        ]
                    }
                )

            # ==========================================
            # 11. PERSISTANCE POSTGRESQL
            # ==========================================

            with self.stage(
                report,
                "postgresql_persistence"
            ):

                persistence = chunk_repository.save_chunks(

                    document,

                    enriched_chunks
                )

                report.persistence_status = persistence[
                    "status"
                ]

                report.persisted_chunks = persistence[
                    "saved_chunks"
                ]

                if (
                    report.persisted_chunks
                    != report.total_chunks
                ):

                    raise RuntimeError(
                        "Persistance incomplete."
                    )

                commit_attempted = True

                db.commit()

                commit_confirmed = True

            report.status = "completed"

            report.current_stage = "completed"

        except Exception as error:

            db.rollback()

            report.status = (

                "commit_uncertain"

                if commit_attempted
                and not commit_confirmed

                else "failed"
            )

            report.errors.append(str(error))

        finally:

            db.close()

            report.execution_time_seconds = round(

                time.perf_counter() - start_time,

                3
            )

            self.save_json(

                prepared_output / "preparation_report.json",

                report.model_dump(mode="json")
            )

        return report