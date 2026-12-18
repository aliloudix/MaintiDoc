import hashlib
from pathlib import Path

import pymupdf


class PDFLoader:

    def __init__(self, file_path: str | Path):

        self.file_path = Path(file_path)

        self.validate_file()


    def validate_file(self):

        if not self.file_path.exists():

            raise FileNotFoundError(
                f"Fichier introuvable : {self.file_path}"
            )

        if not self.file_path.is_file():

            raise ValueError(
                "Le chemin ne correspond pas a un fichier."
            )

        if self.file_path.suffix.lower() != ".pdf":

            raise ValueError(
                "Le fichier doit etre au format PDF."
            )

        if self.file_path.stat().st_size == 0:

            raise ValueError(
                "Le fichier PDF est vide."
            )


    def calculate_sha256(self) -> str:

        sha256 = hashlib.sha256()

        with self.file_path.open("rb") as file:

            for block in iter(
                lambda: file.read(65536),
                b""
            ):

                sha256.update(block)

        return sha256.hexdigest()


    def load(self) -> pymupdf.Document:

        document = pymupdf.open(self.file_path)

        if not document.is_pdf:

            document.close()

            raise ValueError(
                "Le fichier n'est pas un PDF valide."
            )

        if document.needs_pass:

            document.close()

            raise ValueError(
                "Le document PDF est protege."
            )

        if document.page_count == 0:

            document.close()

            raise ValueError(
                "Le document ne contient aucune page."
            )

        return document


    def get_document_info(self) -> dict:

        with self.load() as document:

            return {
                "filename": self.file_path.name,

                "file_size_bytes":
                    self.file_path.stat().st_size,

                "file_size_mb": round(
                    self.file_path.stat().st_size
                    / (1024 * 1024),
                    3
                ),

                "sha256": self.calculate_sha256(),

                "total_pages": document.page_count,

                "pdf_metadata": document.metadata or {}
            }