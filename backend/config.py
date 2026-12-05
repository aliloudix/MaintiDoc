from pathlib import Path
from dotenv import load_dotenv

# Racine du projet MaintiDoc
BASE_DIR = Path(__file__).resolve().parent.parent

# Chargement des variables d'environnement
load_dotenv(BASE_DIR / ".env")

# Dossiers principaux
DATA_DIR = BASE_DIR / "data"

RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
IMAGES_DIR = DATA_DIR / "images"
TABLES_DIR = DATA_DIR / "tables"
DATASETS_DIR = DATA_DIR / "datasets"

DOCS_DIR = BASE_DIR / "docs"
PROMPTS_DIR = BASE_DIR / "prompts"

# Fichiers du corpus
CORPUS_MANIFEST = DATA_DIR / "corpus_manifest.json"
CORPUS_REPORT = PROCESSED_DIR / "corpus_report.json"

# Création des dossiers si nécessaire
for directory in [
    RAW_DIR,
    PROCESSED_DIR,
    IMAGES_DIR,
    TABLES_DIR,
    DATASETS_DIR
]:
    directory.mkdir(parents=True, exist_ok=True)