from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session

from backend.models import (
    Document,
    DocumentElement
)

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement
)


class DocumentRepository:

    def __init__(self, db: Session):

        self.db = db

    def get_document(
        self,
        document_id: str,
        revision: str
    ) -> Document | None:

        statement = select(Document).where(

            Document.document_id == document_id,

            Document.revision == revision
        )

        return self.db.scalar(statement)

    def get_documents(self) -> list[Document]:

        statement = select(Document).order_by(
            Document.created_at.desc()
        )

        return list(
            self.db.scalars(statement).all()
        )

    def document_exists(
        self,
        document_id: str,
        revision: str
    ) -> bool:

        return self.get_document(
            document_id,
            revision
        ) is not None

    def create_document(
        self,
        metadata: DocumentMetadata,
        sha256: str,
        storage_key: str,
        total_pages: int
    ) -> Document:

        existing = self.get_document(

            metadata.document_id,

            metadata.revision
        )

        if existing is not None:

            raise ValueError(
                "Cette revision du document existe deja."
            )

        document = Document(

            document_id=metadata.document_id,

            title=metadata.title,

            filename=metadata.filename,

            revision=metadata.revision,

            language=metadata.language,

            equipment_type=metadata.equipment_type,

            equipment_id=metadata.equipment_id,

            document_type=metadata.document_type,

            access_groups=list(
                metadata.access_groups
            ),

            sha256=sha256,

            storage_key=storage_key,

            total_pages=total_pages,

            status="pending"
        )

        self.db.add(document)

        self.db.flush()

        return document

    def add_elements(
        self,
        document: Document,
        elements: list[ExtractedElement]
    ) -> list[DocumentElement]:

        identifiers = [
            element.element_id
            for element in elements
        ]

        if len(identifiers) != len(set(identifiers)):

            raise ValueError(
                "Identifiants dupliques dans les elements."
            )

        database_elements = []

        for element in elements:

            if (
                element.document_id != document.document_id
                or element.revision != document.revision
            ):

                raise ValueError(
                    "Element associe au mauvais document."
                )

            if not 1 <= element.page_number <= document.total_pages:

                raise ValueError(
                    "Numero de page invalide."
                )

            if (
                not element.access_groups
                or set(element.access_groups)
                != set(document.access_groups)
            ):

                raise ValueError(
                    "Permissions incoherentes."
                )

            database_element = DocumentElement(

                document_fk=document.id,

                element_id=element.element_id,

                element_type=element.element_type.value,

                page_number=element.page_number,

                element_index=element.element_index,

                content=element.content,

                storage_key=element.storage_key,

                bbox=element.bbox,

                element_metadata=dict(
                    element.metadata
                ),

                access_groups=list(
                    element.access_groups
                )
            )

            database_elements.append(
                database_element
            )

        self.db.add_all(database_elements)

        self.db.flush()

        return database_elements

    def get_elements(
        self,
        document: Document
    ) -> list[DocumentElement]:

        statement = (

            select(DocumentElement)

            .where(
                DocumentElement.document_fk == document.id
            )

            .order_by(

                DocumentElement.page_number,

                DocumentElement.element_type,

                DocumentElement.element_index
            )
        )

        return list(
            self.db.scalars(statement).all()
        )

    def get_element_by_id(
        self,
        element_id: str
    ) -> DocumentElement | None:

        statement = select(DocumentElement).where(

            DocumentElement.element_id == element_id
        )

        return self.db.scalar(statement)

    def count_elements(
        self,
        document: Document
    ) -> int:

        statement = (

            select(func.count(DocumentElement.id))

            .where(
                DocumentElement.document_fk == document.id
            )
        )

        return self.db.scalar(statement) or 0

    def get_element_statistics(
        self,
        document: Document
    ) -> dict[str, int]:

        statement = (

            select(

                DocumentElement.element_type,

                func.count(DocumentElement.id)
            )

            .where(
                DocumentElement.document_fk == document.id
            )

            .group_by(
                DocumentElement.element_type
            )
        )

        results = self.db.execute(statement).all()

        return {
            element_type: count
            for element_type, count in results
        }

    def update_status(
        self,
        document: Document,
        status: str
    ) -> Document:

        allowed_statuses = {

            "pending",

            "processing",

            "completed",

            "failed"
        }

        if status not in allowed_statuses:

            raise ValueError(
                f"Statut invalide : {status}"
            )

        document.status = status

        self.db.flush()

        return document

    def delete_elements(
        self,
        document: Document
    ):

        statement = delete(DocumentElement).where(

            DocumentElement.document_fk == document.id
        )

        self.db.execute(statement)

        self.db.flush()