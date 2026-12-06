import hashlib
from tempfile import TemporaryDirectory
from pathlib import Path

from backend.config import RAW_DIR

from backend.core.storage_client import (
    initialize_bucket,
    upload_file,
    download_file,
    list_objects
)


def calculate_sha256(path):

    sha256 = hashlib.sha256()

    with open(path, "rb") as file:

        for block in iter(
            lambda: file.read(65536),
            b""
        ):
            sha256.update(block)

    return sha256.hexdigest()


def main():

    initialize_bucket()

    file_path = (
        RAW_DIR /
        "Manuel_Maintenance_SAN_Projet_Integrateur.pdf"
    )

    object_name = (
        "documents/SAN-MAN-001/1.1/"
        "Manuel_Maintenance_SAN_Projet_Integrateur.pdf"
    )

    print("\n--- UPLOAD ---")

    result = upload_file(
        file_path=str(file_path),
        object_name=object_name,
        content_type="application/pdf"
    )

    print(result)

    print("\n--- LIST OBJECTS ---")

    for obj in list_objects("documents/"):
        print(obj)

    print("\n--- DOWNLOAD ---")

    with TemporaryDirectory() as temp_dir:

        destination = (
            Path(temp_dir) / "test_download.pdf"
        )

        download_file(
            object_name=object_name,
            destination=str(destination)
        )

        original_hash = calculate_sha256(file_path)

        downloaded_hash = calculate_sha256(destination)

        if original_hash != downloaded_hash:

            raise RuntimeError(
                "Le fichier telecharge est different."
            )

        print("[OK] Integrite du document verifiee")

    print("\n[OK] Test de stockage termine")


if __name__ == "__main__":
    main()