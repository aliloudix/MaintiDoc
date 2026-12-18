import argparse
import json
import time

from collections import Counter

from backend.config import (
    CORPUS_MANIFEST,
    PREPARED_DIR
)

from backend.schemas.ingestion import DocumentMetadata

from backend.preprocessing.pipeline import (
    DataPreparationPipeline
)


def parse_arguments():

    parser = argparse.ArgumentParser(

        description="MaintiDoc Data Preparation Pipeline"
    )

    parser.add_argument(

        "--document-id",

        type=str,

        default=None
    )

    parser.add_argument(

        "--revision",

        type=str,

        default=None
    )

    return parser.parse_args()


def main():

    args = parse_arguments()

    start_time = time.perf_counter()

    with open(
        CORPUS_MANIFEST,
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    documents = [

        DocumentMetadata.model_validate(item)

        for item in manifest["documents"]
    ]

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

        raise RuntimeError(
            "Aucun document correspondant."
        )

    print("\n" + "=" * 60)

    print("MAINTIDOC DATA PREPARATION")

    print("=" * 60)

    print(
        f"Documents selectionnes : "
        f"{len(selected_documents)}"
    )

    pipeline = DataPreparationPipeline()

    reports = []

    for index, document in enumerate(
        selected_documents,
        start=1
    ):

        print("\n" + "-" * 60)

        print(
            f"Document {index}/{len(selected_documents)}"
        )

        print(f"ID : {document.document_id}")

        print(f"Revision : {document.revision}")

        report = pipeline.prepare(document)

        reports.append(report)

        print(f"\nStatus : {report.status}")

        print(f"Chunks : {report.total_chunks}")

        print(
            f"Persistence : "
            f"{report.persistence_status}"
        )

        print(
            f"Duration : "
            f"{report.execution_time_seconds}s"
        )

        if report.errors:

            print("\nErrors :")

            for error in report.errors:

                print(f" - {error}")

    statistics = Counter(

        report.status

        for report in reports
    )

    summary = {

        "total_documents": len(reports),

        "completed_documents": statistics.get(
            "completed", 0
        ),

        "failed_documents": statistics.get(
            "failed", 0
        ),

        "uncertain_documents": statistics.get(
            "commit_uncertain", 0
        ),

        "total_chunks": sum(

            report.total_chunks

            for report in reports

            if report.status == "completed"
        ),

        "total_persisted_chunks": sum(

            report.persisted_chunks

            for report in reports

            if report.status == "completed"
        ),

        "execution_time_seconds": round(

            time.perf_counter() - start_time,

            3
        ),

        "documents": [

            report.model_dump(mode="json")

            for report in reports
        ]
    }

    output_path = (

        PREPARED_DIR

        / "preparation_summary.json"
    )

    pipeline.save_json(
        output_path,
        summary
    )

    print("\n" + "=" * 60)

    print("PREPARATION SUMMARY")

    print("=" * 60)

    print(
        f"Completed : "
        f"{summary['completed_documents']}"
    )

    print(
        f"Failed : "
        f"{summary['failed_documents']}"
    )

    print(
        f"Uncertain : "
        f"{summary['uncertain_documents']}"
    )

    print(
        f"Total chunks : "
        f"{summary['total_chunks']}"
    )

    print(
        f"Persisted chunks : "
        f"{summary['total_persisted_chunks']}"
    )

    print(
        f"Execution time : "
        f"{summary['execution_time_seconds']}s"
    )

    print(f"\nReport : {output_path}")

    if any(
        report.status != "completed"
        for report in reports
    ):

        raise SystemExit(1)

    print("\nData Preparation : SUCCESS")


if __name__ == "__main__":

    main()