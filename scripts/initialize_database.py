from sqlalchemy import inspect

from backend.core.database import (
    Base,
    engine
)

from backend.models import (
    Document,
    DocumentElement,
    Chunk
)


def main():

    print("Initialisation de PostgreSQL...")

    Base.metadata.create_all(
        bind=engine
    )

    inspector = inspect(engine)

    tables = inspector.get_table_names()

    required_tables = {
        "documents",
        "document_elements",
        "chunks"
    }

    print("\nTables disponibles :")

    for table in sorted(tables):

        print(f" - {table}")

    missing_tables = required_tables - set(tables)

    if missing_tables:

        raise RuntimeError(
            f"Tables manquantes : {missing_tables}"
        )

    print("\nDatabase initialization : SUCCESS")


if __name__ == "__main__":

    main()