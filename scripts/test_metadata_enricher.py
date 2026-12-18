import json

from collections import Counter

from backend.config import (
    CORPUS_MANIFEST,
    CHUNKS_DIR,
    OCR_DIR
)

from backend.core.database import SessionLocal

from backend.repositories.document_repository import (
    DocumentRepository
)

from backend.schemas.ingestion import DocumentMetadata

from backend.schemas.preprocessing import PreparedChunk

from backend.preprocessing.metadata_enricher import (
    MetadataEnricher
)


def main():

    # ==========================================
    # 1. CHARGEMENT DU MANIFEST
    # ==========================================

    with open(
        CORPUS_MANIFEST,
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    metadata = DocumentMetadata.model_validate(
        manifest["documents"][0]
    )

    document_id = metadata.document_id
    revision = metadata.revision

    # ==========================================
    # 2. CHARGEMENT DES CHUNKS
    # ==========================================

    chunks_path = (
        CHUNKS_DIR
        / document_id
        / revision
        / "chunks.json"
    )

    with open(
        chunks_path,
        encoding="utf-8"
    ) as file:

        chunks_report = json.load(file)

    chunks = [

        PreparedChunk.model_validate(item)

        for item in chunks_report["chunks"]
    ]

    if not chunks:

        raise RuntimeError("Aucun chunk disponible.")

    # ==========================================
    # 3. CHARGEMENT DU RAPPORT OCR
    # ==========================================

    ocr_path = (
        OCR_DIR
        / document_id
        / revision
        / "ocr_results.json"
    )

    with open(
        ocr_path,
        encoding="utf-8"
    ) as file:

        ocr_report = json.load(file)

    # ==========================================
    # 4. RECUPERATION DU DOCUMENT
    # ==========================================

    db = SessionLocal()

    try:

        repository = DocumentRepository(db)

        document = repository.get_document(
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

        if set(document.access_groups) != set(
            metadata.access_groups
        ):

            raise RuntimeError(
                "Droits d'acces incoherents."
            )

        if (
            chunks_report["document_id"] != document_id
            or chunks_report["revision"] != revision
            or chunks_report["source_sha256"] != document.sha256
        ):

            raise RuntimeError(
                "Rapport de chunking obsolete ou invalide."
            )

        elements = repository.get_elements(document)

        # ==========================================
        # 5. INITIALISATION
        # ==========================================

        enricher = MetadataEnricher(
            document_metadata=metadata,
            source_sha256=document.sha256,
            original_storage_key=document.storage_key,
            total_pages=document.total_pages
        )

        enricher.register_database_elements(elements)

        enricher.register_ocr_results(ocr_report)

        # ==========================================
        # 6. ENRICHISSEMENT
        # ==========================================

        enriched_chunks = enricher.enrich_chunks(
            chunks
        )

        statistics = Counter(

            chunk.chunk_type.value

            for chunk in enriched_chunks
        )

        # ==========================================
        # 7. GENERATION DU RAPPORT
        # ==========================================

        report = {

            "document_id": document_id,

            "revision": revision,

            "source_sha256": document.sha256,

            "access_groups": metadata.access_groups,

            "total_chunks": len(enriched_chunks),

            "registered_sources": len(
                enricher.source_registry
            ),

            "statistics": dict(statistics),

            "total_source_references": sum(

                len(chunk.source_references)

                for chunk in enriched_chunks
            ),

            "chunks": [

                chunk.model_dump(mode="json")

                for chunk in enriched_chunks
            ]
        }

        output_path = (
            CHUNKS_DIR
            / document_id
            / revision
            / "enriched_chunks.json"
        )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                report,
                file,
                ensure_ascii=False,
                indent=4
            )

        # ==========================================
        # 8. AFFICHAGE DES RESULTATS
        # ==========================================

        print("\n" + "=" * 60)

        print("METADATA ENRICHMENT REPORT")

        print("=" * 60)

        print(f"Document : {document_id}")
        print(f"Revision : {revision}")

        print(
            f"Sources enregistrees : "
            f"{len(enricher.source_registry)}"
        )

        print(f"Chunks initiaux : {len(chunks)}")

        print(
            f"Chunks enrichis : {len(enriched_chunks)}"
        )

        print(
            f"References totales : "
            f"{report['total_source_references']}"
        )

        for chunk_type, count in statistics.items():

            print(f"{chunk_type} : {count}")

        print("\nExemple de payload Qdrant :\n")

        print(
            json.dumps(
                enriched_chunks[0].to_qdrant_payload(),
                ensure_ascii=False,
                indent=4
            )
        )

        print(f"\nRapport sauvegarde : {output_path}")

        print("\nMetadata enrichment : SUCCESS")

    finally:

        db.close()


if __name__ == "__main__":

    main()