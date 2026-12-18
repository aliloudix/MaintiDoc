import json

from backend.config import (
    CORPUS_MANIFEST,
    CHUNKS_DIR
)

from backend.core.database import SessionLocal

from backend.repositories.document_repository import (
    DocumentRepository
)

from backend.repositories.chunk_repository import (
    ChunkRepository
)

from backend.schemas.ingestion import DocumentMetadata

from backend.schemas.preprocessing import EnrichedChunk


def main():

    # ==========================================
    # CHARGEMENT DU MANIFEST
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
    # CHARGEMENT DES CHUNKS ENRICHIS
    # ==========================================

    chunks_path = (

        CHUNKS_DIR

        / document_id

        / revision

        / "enriched_chunks.json"
    )

    with open(
        chunks_path,
        encoding="utf-8"
    ) as file:

        report = json.load(file)

    chunks = [

        EnrichedChunk.model_validate(item)

        for item in report["chunks"]
    ]

    if not chunks:

        raise RuntimeError(
            "Aucun chunk enrichi disponible."
        )

    # ==========================================
    # CONNEXION POSTGRESQL
    # ==========================================

    db = SessionLocal()

    try:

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

        if (

            report["document_id"] != document_id

            or report["revision"] != revision

            or report["source_sha256"] != document.sha256

        ):

            raise RuntimeError(
                "Rapport de preparation invalide."
            )

        if set(report["access_groups"]) != set(
            document.access_groups
        ):

            raise RuntimeError(
                "Droits d'acces incoherents."
            )

        # ==========================================
        # ENREGISTREMENT
        # ==========================================

        result = chunk_repository.save_chunks(
            document,
            chunks
        )

        statistics = chunk_repository.get_statistics(
            document
        )

        if statistics["total_chunks"] != len(chunks):

            raise RuntimeError(
                "Validation de persistance echouee."
            )

        db.commit()

    except Exception:

        db.rollback()

        raise

    finally:

        db.close()

    # ==========================================
    # RAPPORT DE PERSISTANCE
    # ==========================================

    persistence_report = {

        "document_id": document_id,

        "revision": revision,

        "source_sha256": report["source_sha256"],

        **result,

        **statistics
    }

    output_path = (

        CHUNKS_DIR

        / document_id

        / revision

        / "persistence_report.json"
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            persistence_report,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("\n" + "=" * 60)

    print("CHUNK PERSISTENCE REPORT")

    print("=" * 60)

    print(

        json.dumps(
            persistence_report,
            ensure_ascii=False,
            indent=4
        )
    )

    print(f"\nRapport : {output_path}")

    print("\nChunk persistence : SUCCESS")


if __name__ == "__main__":

    main()