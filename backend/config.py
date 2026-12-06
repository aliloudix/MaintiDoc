import os
from pathlib import Path
from dotenv import load_dotenv


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
IMAGES_DIR = DATA_DIR / "images"
TABLES_DIR = DATA_DIR / "tables"
DATASETS_DIR = DATA_DIR / "datasets"

DOCS_DIR = BASE_DIR / "docs"
PROMPTS_DIR = BASE_DIR / "prompts"

CORPUS_MANIFEST = DATA_DIR / "corpus_manifest.json"
CORPUS_REPORT = PROCESSED_DIR / "corpus_report.json"


for directory in [
    RAW_DIR,
    PROCESSED_DIR,
    IMAGES_DIR,
    TABLES_DIR,
    DATASETS_DIR
]:
    directory.mkdir(parents=True, exist_ok=True)


# ==========================================
# APPLICATION
# ==========================================

APP_NAME = os.getenv("APP_NAME", "MaintiDoc")
APP_ENV = os.getenv("APP_ENV", "development")


# ==========================================
# QDRANT
# ==========================================

QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))

QDRANT_TEXT_COLLECTION = os.getenv(
    "QDRANT_TEXT_COLLECTION",
    "maintidoc_text"
)

QDRANT_IMAGE_COLLECTION = os.getenv(
    "QDRANT_IMAGE_COLLECTION",
    "maintidoc_images"
)


# ==========================================
# POSTGRESQL
# ==========================================

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))

POSTGRES_DB = os.getenv("POSTGRES_DB", "maintidoc")
POSTGRES_USER = os.getenv("POSTGRES_USER", "maintidoc")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")


# ==========================================
# S3 OBJECT STORAGE
# ==========================================

S3_ENDPOINT = os.getenv("S3_ENDPOINT", "localhost:9010")
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY")
S3_BUCKET = os.getenv("S3_BUCKET", "maintidoc")

S3_SECURE = (
    os.getenv("S3_SECURE", "false").lower() == "true"
)