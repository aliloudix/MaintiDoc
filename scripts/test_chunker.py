import json

from collections import Counter

from statistics import mean

from backend.config import (
    CHUNKS_DIR,
    PREPARED_DIR,
    CORPUS_MANIFEST,
    CHUNK_SIZE
)

from backend.core.database import SessionLocal

from backend.repositories.document_repository import (
    DocumentRepository
)

from backend.schemas.ingestion import (
    DocumentMetadata
)

from backend.schemas.preprocessing import (
    LayoutBlock,
    PreparedTable,
    EnrichedImage
)

from backend.preprocessing.chunker import (
    MultimodalChunker
)


def load_json(path):

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def main():

    print("=" * 60)

    print("MAINTIDOC - MULTIMODAL CHUNKING")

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

    tables_report = load_json(

        prepared_directory
        / "prepared_tables.json"
    )

    images_report = load_json(

        prepared_directory
        / "enriched_images.json"
    )

    # ==========================================
    # VALIDATION DE LA PROVENANCE
    # ==========================================

    with SessionLocal() as db:

        repository = DocumentRepository(db)

        document = repository.get_document(

            metadata.document_id,

            metadata.revision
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
                "Permissions incoherentes."
            )

        source_sha256 = document.sha256

        total_pages = document.total_pages

    for report in (

        layout_report,

        tables_report,

        images_report
    ):

        if (

            report["document_id"]
            != metadata.document_id

            or report["revision"]
            != metadata.revision

            or report["source_sha256"]
            != source_sha256
        ):

            raise RuntimeError(
                "Rapports documentaires incompatibles."
            )

    # ==========================================
    # CHARGEMENT DES DONNEES PREPAREES
    # ==========================================

    blocks = [

        LayoutBlock.model_validate(item)

        for item in layout_report["blocks"]
    ]

    tables = [

        PreparedTable.model_validate(item)

        for item in tables_report["tables"]
    ]

    images = [

        EnrichedImage.model_validate(item)

        for item in images_report["images"]
    ]

    # ==========================================
    # GENERATION DES CHUNKS
    # ==========================================

    chunker = MultimodalChunker(metadata)

    for source in [*blocks, *tables, *images]:

        chunker.validate_source(source)

        if not 1 <= source.page_number <= total_pages:

            raise RuntimeError(
                "Numero de page invalide."
            )

    chunks = chunker.chunk_document(

        blocks,

        tables,

        images
    )

    if not chunks:

        raise RuntimeError(
            "Aucun chunk genere."
        )

    # ==========================================
    # VALIDATION
    # ==========================================

    chunk_ids = [

        chunk.chunk_id

        for chunk in chunks
    ]

    if len(chunk_ids) != len(set(chunk_ids)):

        raise RuntimeError(
            "Identifiants de chunks dupliques."
        )

    for chunk in chunks:

        actual_count = chunker.count_tokens(
            chunk.content
        )

        if actual_count != chunk.token_count:

            raise RuntimeError(
                "Nombre de tokens incoherent."
            )

        if actual_count > CHUNK_SIZE:

            raise RuntimeError(
                "Chunk trop long."
            )

        if not chunk.source_ids:

            raise RuntimeError(
                "Chunk sans source."
            )

        if set(chunk.access_groups) != set(
            metadata.access_groups
        ):

            raise RuntimeError(
                "Permissions de chunk incoherentes."
            )

    # ==========================================
    # STATISTIQUES
    # ==========================================

    statistics = Counter(

        chunk.chunk_type.value

        for chunk in chunks
    )

    token_counts = [

        chunk.token_count

        for chunk in chunks
    ]

    report = {

        "document_id": metadata.document_id,

        "revision": metadata.revision,

        "source_sha256": source_sha256,

        "tokenizer": chunker.tokenizer.MODEL_NAME,

        "chunk_size": chunker.chunk_size,

        "chunk_overlap": chunker.chunk_overlap,

        "total_chunks": len(chunks),

        "statistics": dict(statistics),

        "total_tokens": sum(token_counts),

        "min_tokens": min(token_counts),

        "max_tokens": max(token_counts),

        "average_tokens": round(
            mean(token_counts),
            2
        ),

        "chunks": [

            chunk.model_dump(mode="json")

            for chunk in chunks
        ]
    }

    output_directory = (

        CHUNKS_DIR

        / metadata.document_id

        / metadata.revision
    )

    output_directory.mkdir(

        parents=True,

        exist_ok=True
    )

    output_path = (

        output_directory

        / "chunks.json"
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

    print("Total chunks :", len(chunks))

    print("Text chunks :", statistics["text"])

    print("Table chunks :", statistics["table"])

    print("Image chunks :", statistics["image"])

    print("Tokens minimum :", min(token_counts))

    print("Tokens maximum :", max(token_counts))

    print(
        "Tokens moyens :",
        round(mean(token_counts), 2)
    )

    print("\nEXEMPLES")

    for chunk_type in (
        "text",
        "table",
        "image"
    ):

        example = next(

            (

                chunk

                for chunk in chunks

                if chunk.chunk_type.value == chunk_type
            ),

            None
        )

        if example:

            print("\n" + "-" * 60)

            print("Type :", chunk_type)

            print("ID :", example.chunk_id)

            print("Tokens :", example.token_count)

            print("Pages :", example.page_numbers)

            print(example.content[:700])

    print("\nRapport :", output_path)

    print("\n[OK] Chunking multimodal termine")


if __name__ == "__main__":

    main()