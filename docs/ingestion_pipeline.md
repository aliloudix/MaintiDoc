# MaintiDoc - Pipeline d'ingestion multimodale

## Objectif

Automatiser l'extraction, la validation et la
persistance des documents techniques multimodaux.

## Technologies

- Python 3.14
- PyMuPDF
- Pillow
- Pydantic
- SQLAlchemy
- PostgreSQL
- RustFS
- Pytest

## Etapes du pipeline

1. Chargement du document PDF.
2. Calcul de l'empreinte SHA-256.
3. Verification des doublons.
4. Extraction des textes.
5. Extraction des tableaux.
6. Extraction des images.
7. Rendu des pages.
8. Construction des metadonnees.
9. Controle de qualite.
10. Stockage dans RustFS.
11. Persistance dans PostgreSQL.
12. Generation du rapport d'ingestion.

## Fonctionnalites

- Gestion des revisions documentaires.
- Identifiants uniques.
- Heritage des permissions.
- Verification de l'integrite des fichiers.
- Prevention des doublons.
- Transactions PostgreSQL.
- Nettoyage compensatoire RustFS.

## Execution

python -m scripts.ingest_documents

## Tests

python -m pytest -m unit

python -m pytest -m integration

## Limites

- OCR non encore implemente.
- Chunking non encore implemente.
- Embeddings non encore generes.
- Ingestion concurrente non validee.
- Recuperation des objets orphelins a renforcer.
- Exactitude semantique des extractions a evaluer.

## Prochaine etape

OCR, chunking intelligent et enrichissement
des metadonnees.