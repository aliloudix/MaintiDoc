from sqlalchemy import text

from backend.core.qdrant_client import get_qdrant_client
from backend.core.database import engine
from backend.core.storage_client import initialize_bucket


def check_qdrant():

    try:

        client = get_qdrant_client()

        try:
            collections = client.get_collections()

            print("[OK] Qdrant connecte")
            print("Collections :", len(collections.collections))

        finally:
            client.close()

        return True

    except Exception as error:

        print("[ERREUR] Qdrant :", error)

        return False


def check_postgres():

    try:

        with engine.connect() as connection:

            result = connection.execute(
                text("SELECT current_database()")
            )

            database = result.scalar()

        print("[OK] PostgreSQL connecte")
        print("Base de donnees :", database)

        return True

    except Exception as error:

        print("[ERREUR] PostgreSQL :", error)

        return False


def check_storage():

    try:

        client = initialize_bucket()

        buckets = client.list_buckets()

        print("[OK] RustFS connecte")
        print("Buckets :", [b.name for b in buckets])

        return True

    except Exception as error:

        print("[ERREUR] RustFS :", error)

        return False


def main():

    print("=" * 50)
    print("MAINTIDOC - VERIFICATION DES SERVICES")
    print("=" * 50)

    results = [
        check_qdrant(),
        check_postgres(),
        check_storage()
    ]

    print("=" * 50)

    print(
        f"Services operationnels : {sum(results)}/3"
    )

    if all(results):

        print("Infrastructure operationnelle")

    else:

        print("Certains services sont indisponibles")

        raise SystemExit(1)


if __name__ == "__main__":
    main()