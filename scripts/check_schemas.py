import json

from backend.config import CORPUS_MANIFEST

from backend.schemas.ingestion import DocumentMetadata


def main():

    print("=" * 50)
    print("MAINTIDOC - VALIDATION DU CORPUS")
    print("=" * 50)

    with open(
        CORPUS_MANIFEST,
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    documents = manifest["documents"]

    for document in documents:

        validated = DocumentMetadata.model_validate(
            document
        )

        print("\n[OK] Document valide")

        print(
            validated.model_dump_json(
                indent=4
            )
        )

    print("\nDocuments valides :", len(documents))

    print("[OK] Validation terminee")


if __name__ == "__main__":

    main()