import hashlib
import json
import re
import uuid

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.config import S3_BUCKET

from backend.core.storage_client import (
    get_storage_client,
    initialize_bucket,
    upload_file,
    download_file
)

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)


class StorageService:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.document_metadata = document_metadata

        self.run_id = uuid.uuid4().hex

        document_id = self.validate_segment(
            document_metadata.document_id
        )

        revision = self.validate_segment(
            document_metadata.revision
        )

        self.base_prefix = (
            f"documents/{document_id}/"
            f"{revision}/runs/{self.run_id}"
        )

        self.uploaded_objects = []

        self.client = initialize_bucket()

    @staticmethod
    def validate_segment(value: str) -> str:

        if (
            not re.fullmatch(r"[A-Za-z0-9._-]+", value)
            or value in {".", ".."}
        ):

            raise ValueError(
                f"Segment de stockage invalide : {value}"
            )

        return value

    @staticmethod
    def calculate_sha256(
        file_path: str | Path
    ) -> str:

        sha256 = hashlib.sha256()

        with Path(file_path).open("rb") as file:

            for block in iter(
                lambda: file.read(65536),
                b""
            ):

                sha256.update(block)

        return sha256.hexdigest()

    def build_storage_key(
        self,
        category: str,
        filename: str
    ) -> str:

        allowed_categories = {
            "original",
            "images",
            "tables",
            "pages",
            "metadata"
        }

        if category not in allowed_categories:

            raise ValueError(
                f"Categorie invalide : {category}"
            )

        filename = self.validate_segment(filename)

        return (
            f"{self.base_prefix}/"
            f"{category}/{filename}"
        )

    def upload_asset(
        self,
        file_path: str | Path,
        category: str,
        content_type: str
    ) -> str:

        path = Path(file_path)

        if not path.is_file():

            raise FileNotFoundError(path)

        storage_key = self.build_storage_key(

            category=category,

            filename=path.name
        )

        if storage_key in self.uploaded_objects:

            raise ValueError(
                f"Objet deja transfere : {storage_key}"
            )

        local_hash = self.calculate_sha256(path)

        # Enregistrer la cle avant le transfert
        # pour permettre le nettoyage en cas d'erreur.
        self.uploaded_objects.append(storage_key)

        upload_file(

            file_path=str(path),

            object_name=storage_key,

            content_type=content_type
        )

        # Verification de la taille

        remote_object = self.client.stat_object(

            bucket_name=S3_BUCKET,

            object_name=storage_key
        )

        if remote_object.size != path.stat().st_size:

            raise RuntimeError(
                f"Taille distante incorrecte : {storage_key}"
            )

        # Verification SHA256 apres telechargement

        with TemporaryDirectory() as temp_directory:

            downloaded_path = (
                Path(temp_directory) / path.name
            )

            download_file(

                object_name=storage_key,

                destination=str(downloaded_path)
            )

            remote_hash = self.calculate_sha256(
                downloaded_path
            )

        if local_hash != remote_hash:

            raise RuntimeError(
                f"Integrite compromise : {storage_key}"
            )

        print(f"[OK] Upload : {storage_key}")

        return storage_key

    def upload_original(
        self,
        file_path: str | Path
    ) -> str:

        return self.upload_asset(

            file_path=file_path,

            category="original",

            content_type="application/pdf"
        )

    def upload_element(
        self,
        element: ExtractedElement
    ) -> ExtractedElement:

        if (
            element.document_id
            != self.document_metadata.document_id
            or element.revision
            != self.document_metadata.revision
            or set(element.access_groups)
            != set(self.document_metadata.access_groups)
        ):

            raise ValueError(
                "Element ou permissions incoherents."
            )

        # Travailler sur une copie de l'element

        element = element.model_copy(deep=True)

        # Les textes sont stockes dans PostgreSQL

        if element.element_type == ElementType.TEXT:

            return element

        if not element.local_path:

            raise ValueError(
                f"Fichier absent : {element.element_id}"
            )

        # Traitement des images

        if element.element_type == ElementType.IMAGE:

            element.storage_key = self.upload_asset(

                file_path=element.local_path,

                category="images",

                content_type="image/png"
            )

        # Traitement des pages

        elif element.element_type == ElementType.PAGE:

            element.storage_key = self.upload_asset(

                file_path=element.local_path,

                category="pages",

                content_type="image/png"
            )

        # Traitement des tableaux

        elif element.element_type == ElementType.TABLE:

            json_key = self.upload_asset(

                file_path=element.local_path,

                category="tables",

                content_type="application/json"
            )

            csv_path = element.metadata.get("csv_path")

            if not csv_path:

                raise ValueError(
                    "Fichier CSV manquant."
                )

            csv_key = self.upload_asset(

                file_path=csv_path,

                category="tables",

                content_type="text/csv"
            )

            element.storage_key = json_key

            element.metadata["json_storage_key"] = json_key

            element.metadata["csv_storage_key"] = csv_key

            element.metadata.pop("csv_path", None)

            element.metadata.pop("json_path", None)

        # Les chemins locaux ne doivent pas etre
        # utilises comme references persistantes.

        element.local_path = None

        return element

    def upload_elements(
        self,
        elements: list[ExtractedElement]
    ) -> list[ExtractedElement]:

        return [

            self.upload_element(element)

            for element in elements
        ]

    def upload_json_report(
        self,
        filename: str,
        data: dict | list
    ) -> str:

        filename = self.validate_segment(filename)

        with TemporaryDirectory() as temp_directory:

            output_path = (
                Path(temp_directory) / filename
            )

            with output_path.open(
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    data,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

            return self.upload_asset(

                file_path=output_path,

                category="metadata",

                content_type="application/json"
            )

    def get_upload_statistics(self) -> dict:

        return {

            "run_id": self.run_id,

            "bucket": S3_BUCKET,

            "prefix": self.base_prefix,

            "total_uploaded_objects":
                len(self.uploaded_objects),

            "objects":
                list(self.uploaded_objects)
        }

    def cleanup_uploaded_objects(self):

        client = get_storage_client()

        failed_objects = []

        for storage_key in reversed(
            self.uploaded_objects
        ):

            try:

                client.remove_object(

                    bucket_name=S3_BUCKET,

                    object_name=storage_key
                )

                print(
                    f"[OK] Objet nettoye : {storage_key}"
                )

            except Exception as error:

                failed_objects.append(storage_key)

                print(
                    f"[ERROR] Nettoyage impossible : "
                    f"{storage_key} : {error}"
                )

        self.uploaded_objects = failed_objects

        if failed_objects:

            raise RuntimeError(
                f"Objets non nettoyes : {failed_objects}"
            )