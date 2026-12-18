from backend.schemas.ingestion import DocumentMetadata

from backend.schemas.preprocessing import (
    PreparedChunk,
    EnrichedChunk,
    SourceReference
)


class MetadataEnricher:

    def __init__(
        self,
        document_metadata: DocumentMetadata,
        source_sha256: str,
        original_storage_key: str,
        total_pages: int
    ):

        self.document_metadata = document_metadata
        self.source_sha256 = source_sha256
        self.original_storage_key = original_storage_key
        self.total_pages = total_pages

        self.source_registry = {}

    # ==========================================
    # VALIDATION DES SOURCES
    # ==========================================

    def validate_identity(
        self,
        document_id,
        revision,
        access_groups
    ):

        if document_id != self.document_metadata.document_id:

            raise ValueError("Document ID invalide.")

        if revision != self.document_metadata.revision:

            raise ValueError("Revision invalide.")

        if set(access_groups) != set(
            self.document_metadata.access_groups
        ):

            raise ValueError("Access groups invalides.")

    # ==========================================
    # ENREGISTREMENT DES REFERENCES
    # ==========================================

    def register_reference(
        self,
        reference: SourceReference
    ):

        if reference.source_id in self.source_registry:

            raise ValueError(
                f"Source dupliquee : {reference.source_id}"
            )

        if not 1 <= reference.page_number <= self.total_pages:

            raise ValueError("Numero de page invalide.")

        self.source_registry[
            reference.source_id
        ] = reference

    # ==========================================
    # SOURCES POSTGRESQL
    # ==========================================

    def register_database_elements(
        self,
        elements
    ):

        for element in elements:

            self.validate_identity(
                document_id=element.document.document_id,
                revision=element.document.revision,
                access_groups=element.access_groups
            )

            reference = SourceReference(
                source_id=element.element_id,
                source_type=element.element_type,
                page_number=element.page_number,
                bbox=element.bbox,
                storage_key=element.storage_key
            )

            self.register_reference(reference)

    # ==========================================
    # SOURCES OCR
    # ==========================================

    def register_ocr_results(
        self,
        ocr_report: dict
    ):

        self.validate_identity(
            document_id=ocr_report["document_id"],
            revision=ocr_report["revision"],
            access_groups=ocr_report["access_groups"]
        )

        if ocr_report["source_sha256"] != self.source_sha256:

            raise ValueError("Rapport OCR obsolete.")

        if ocr_report.get("failed_regions", 0) > 0:

            raise ValueError("Le rapport contient des erreurs OCR.")

        for result in ocr_report["results"]:

            if result["status"] != "completed":

                continue

            if not result.get("text", "").strip():

                continue

            page_number = result["page_number"]
            region_index = result["region_index"]

            source_id = (
                f"{self.document_metadata.document_id}:"
                f"{self.document_metadata.revision}:"
                f"P{page_number:03d}:"
                f"OCR:{region_index:03d}"
            )

            reference = SourceReference(
                source_id=source_id,
                source_type="ocr",
                page_number=page_number,
                bbox=result.get("bbox"),
                storage_key=None
            )

            self.register_reference(reference)

    # ==========================================
    # RESOLUTION DES REFERENCES
    # ==========================================

    def resolve_references(
        self,
        source_ids: list[str]
    ) -> list[SourceReference]:

        references = []

        for source_id in dict.fromkeys(source_ids):

            if source_id not in self.source_registry:

                raise ValueError(
                    f"Source introuvable : {source_id}"
                )

            references.append(
                self.source_registry[source_id]
            )

        return references

    # ==========================================
    # ENRICHISSEMENT D'UN CHUNK
    # ==========================================

    def enrich_chunk(
        self,
        chunk: PreparedChunk
    ) -> EnrichedChunk:

        self.validate_identity(
            document_id=chunk.document_id,
            revision=chunk.revision,
            access_groups=chunk.access_groups
        )

        if chunk.equipment_type != self.document_metadata.equipment_type:

            raise ValueError("Equipment type invalide.")

        if chunk.equipment_id != self.document_metadata.equipment_id:

            raise ValueError("Equipment ID invalide.")

        references = self.resolve_references(
            chunk.source_ids
        )

        reference_pages = sorted({
            reference.page_number
            for reference in references
        })

        if not set(chunk.page_numbers).issubset(
            set(reference_pages)
        ):

            raise ValueError(
                f"Pages incoherentes : {chunk.chunk_id}"
            )

        valid_storage_keys = {
            reference.storage_key
            for reference in references
            if reference.storage_key
        }

        if not set(chunk.storage_keys).issubset(
            valid_storage_keys
        ):

            raise ValueError(
                f"Storage keys invalides : {chunk.chunk_id}"
            )

        return EnrichedChunk(
            **chunk.model_dump(),

            document_title=self.document_metadata.title,

            document_type=self.document_metadata.document_type,

            language=self.document_metadata.language,

            source=self.document_metadata.source,

            source_sha256=self.source_sha256,

            original_storage_key=self.original_storage_key,

            source_references=references,

            reference_pages=reference_pages
        )

    # ==========================================
    # ENRICHISSEMENT DU DOCUMENT
    # ==========================================

    def enrich_chunks(
        self,
        chunks: list[PreparedChunk]
    ) -> list[EnrichedChunk]:

        enriched_chunks = []

        seen_ids = set()

        for chunk in chunks:

            if chunk.chunk_id in seen_ids:

                raise ValueError(
                    f"Chunk duplique : {chunk.chunk_id}"
                )

            enriched_chunk = self.enrich_chunk(chunk)

            enriched_chunks.append(enriched_chunk)

            seen_ids.add(chunk.chunk_id)

        return enriched_chunks