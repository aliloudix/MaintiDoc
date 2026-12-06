# Infrastructure MaintiDoc

## Technologies

- Qdrant : stockage vectoriel.
- PostgreSQL : stockage relationnel.
- RustFS : stockage d'objets compatible S3.
- Docker Compose : orchestration des services.

## Adaptation technique

MinIO a été remplacé par RustFS à la suite
de problèmes de téléchargement de son image Docker.

L'architecture de stockage compatible S3 est conservée.

## Ports locaux

- Qdrant : 6333 et 6334
- PostgreSQL : 5432
- RustFS API : 9010
- RustFS Console : 9011

## Sécurité

- Services accessibles uniquement en local.
- Identifiants stockés dans le fichier .env.
- Aucun secret publié sur GitHub.
- Volumes Docker persistants.

## Validation

- python -m scripts.check_services
- python -m scripts.test_storage