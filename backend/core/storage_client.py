from pathlib import Path
from minio import Minio

from backend.config import (
    S3_ENDPOINT,
    S3_ACCESS_KEY,
    S3_SECRET_KEY,
    S3_BUCKET,
    S3_SECURE
)


def get_storage_client() -> Minio:

    if not S3_ACCESS_KEY or not S3_SECRET_KEY:
        raise ValueError(
            "Les identifiants S3 sont manquants."
        )

    return Minio(
        endpoint=S3_ENDPOINT,
        access_key=S3_ACCESS_KEY,
        secret_key=S3_SECRET_KEY,
        secure=S3_SECURE
    )


def initialize_bucket():

    client = get_storage_client()

    if not client.bucket_exists(S3_BUCKET):

        client.make_bucket(S3_BUCKET)

        print(f"Bucket cree : {S3_BUCKET}")

    else:

        print(f"Bucket existant : {S3_BUCKET}")

    return client


def upload_file(
    file_path: str,
    object_name: str,
    content_type: str = "application/octet-stream"
):

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(file_path)

    client = get_storage_client()

    result = client.fput_object(
        bucket_name=S3_BUCKET,
        object_name=object_name,
        file_path=str(path),
        content_type=content_type
    )

    return {
        "bucket": S3_BUCKET,
        "object_name": result.object_name,
        "etag": result.etag
    }


def download_file(
    object_name: str,
    destination: str
):

    path = Path(destination)

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    client = get_storage_client()

    client.fget_object(
        bucket_name=S3_BUCKET,
        object_name=object_name,
        file_path=str(path)
    )

    return str(path)


def list_objects(prefix: str = ""):

    client = get_storage_client()

    objects = client.list_objects(
        bucket_name=S3_BUCKET,
        prefix=prefix,
        recursive=True
    )

    return [
        {
            "object_name": obj.object_name,
            "size": obj.size
        }
        for obj in objects
    ]