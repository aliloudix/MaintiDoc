import argparse
import json
import time

from collections import Counter

from backend.config import (
    CORPUS_MANIFEST,
    PROCESSED_DIR
)

from backend.schemas.ingestion import (
    DocumentMetadata
)

from backend.ingestion.pipeline import (
    IngestionPipeline
)


def main():

    parser = argparse.ArgumentParser(

        description=(
            "MaintiDoc - Pipeline "
            "d'ingestion multimodale"
        )
    )

    parser.add_argument(

        "--document-id",

        type=str,

        default=None,

        help="Identifiant du document a ingerer"
    )

    parser.add_argument(

        "--revision",

        type=str,

        default=None,

        help="Revision du document a ingerer"
    )

    parser.add_argument(

        "--dpi",

        type=int,

        default=200,

        choices=range(72, 301),

        metavar="72-300",

        help="Resolution des pages rendues"
    )

    args = parser.parse_args()

    start_time = time.perf_counter()

    print("=" * 60)

    print("MAINTIDOC - INGESTION MULTIMODALE")

    print("=" * 60)

    # 1. Charger le manifeste

    if not CORPUS_MANIFEST.is_file():

        raise FileNotFoundError(
            CORPUS_MANIFEST
        )

    with CORPUS_MANIFEST.open(
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    documents = [

        DocumentMetadata.model_validate(item)

        for item in manifest["documents"]
    ]

    # 2. Filtrer les documents

    selected_documents = [

        document

        for document in documents

        if document.status == "active"

        and (

            args.document_id is None

            or document.document_id == args.document_id
        )

        and (

            args.revision is None

            or document.revision == args.revision
        )
    ]

    if not selected_documents:

        print(
            "[ERROR] Aucun document correspondant."
        )

        raise SystemExit(1)

    print(
        "Documents selectionnes :",
        len(selected_documents)
    )

    # 3. Initialiser le pipeline

    pipeline = IngestionPipeline(

        render_dpi=args.dpi
    )

    reports = []

    # 4. Ingerer les documents

    for index, metadata in enumerate(

        selected_documents,

        start=1
    ):

        print(
            f"\nDocument {index}/"
            f"{len(selected_documents)}"
        )

        report = pipeline.ingest(
            metadata
        )

        reports.append(report)

    # 5. Calculer les statistiques

    statuses = Counter(

        report.status

        for report in reports
    )

    completed = statuses.get(
        "completed", 0
    )

    skipped = statuses.get(
        "skipped", 0
    )

    failed = statuses.get(
        "failed", 0
    )

    uncertain = statuses.get(
        "commit_uncertain", 0
    )

    execution_time = round(

        time.perf_counter() - start_time,

        3
    )

    # 6. Construire le rapport global

    summary = {

        "corpus_name": manifest.get(
            "corpus_name"
        ),

        "corpus_version": manifest.get(
            "corpus_version"
        ),

        "total_documents": len(reports),

        "completed": completed,

        "skipped": skipped,

        "failed": failed,

        "commit_uncertain": uncertain,

        "execution_time_seconds": execution_time,

        "documents": [

            report.model_dump(mode="json")

            for report in reports
        ]
    }

    # 7. Sauvegarder le rapport

    PROCESSED_DIR.mkdir(

        parents=True,

        exist_ok=True
    )

    summary_path = (

        PROCESSED_DIR /

        "ingestion_summary.json"
    )

    with summary_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(

            summary,

            file,

            indent=4,

            ensure_ascii=False
        )

    # 8. Afficher le bilan

    print("\n" + "=" * 60)

    print("BILAN GLOBAL")

    print("=" * 60)

    print("Documents :", len(reports))

    print("Reussis :", completed)

    print("Ignores :", skipped)

    print("Echecs :", failed)

    print("Commits incertains :", uncertain)

    print("Temps total :", execution_time, "s")

    print("Rapport :", summary_path)

    if failed or uncertain:

        raise SystemExit(1)

    print("\n[OK] Traitement du corpus termine")


if __name__ == "__main__":

    main()