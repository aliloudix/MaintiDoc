import os
from pathlib import Path
from dotenv import load_dotenv


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
OCR_DIR = DATA_DIR / "ocr"
CHUNKS_DIR = DATA_DIR / "chunks"
PREPARED_DIR = DATA_DIR / "prepared"
PAGES_DIR = DATA_DIR / "pages"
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

# OCR configuration

OCR_ENABLED = (
    os.getenv("OCR_ENABLED", "true").lower() == "true"
)

TESSERACT_CMD = os.getenv(
    "TESSERACT_CMD",
    "tesseract"
)

OCR_LANGUAGES = os.getenv(
    "OCR_LANGUAGES",
    "fra+eng"
)

OCR_DPI = int(
    os.getenv("OCR_DPI", "300")
)

OCR_MIN_TEXT_LENGTH = int(
    os.getenv("OCR_MIN_TEXT_LENGTH", "50")
)

# Chunking configuration

CHUNK_SIZE = int(
    os.getenv("CHUNK_SIZE", "512")
)

CHUNK_OVERLAP = int(
    os.getenv("CHUNK_OVERLAP", "64")
)

for directory in [
    OCR_DIR,
    CHUNKS_DIR,
    PREPARED_DIR
]:
    directory.mkdir(
        parents=True,
        exist_ok=True
    )

OCR_MIN_IMAGE_COVERAGE = float(
    os.getenv("OCR_MIN_IMAGE_COVERAGE", "0.50")
)

OCR_MIN_IMAGE_AREA_RATIO = float(
    os.getenv("OCR_MIN_IMAGE_AREA_RATIO", "0.05")
)

OCR_MIN_ALPHANUMERIC_RATIO = float(
    os.getenv("OCR_MIN_ALPHANUMERIC_RATIO", "0.50")
)

OCR_MIN_CONFIDENCE = float(
    os.getenv("OCR_MIN_CONFIDENCE", "60")
)

OCR_TIMEOUT = int(
    os.getenv("OCR_TIMEOUT", "60")
)

OCR_PAGE_PSM = int(
    os.getenv("OCR_PAGE_PSM", "3")
)

OCR_IMAGE_PSM = int(
    os.getenv("OCR_IMAGE_PSM", "11")
)

LAYOUT_HEADER_RATIO = float(
    os.getenv("LAYOUT_HEADER_RATIO", "0.10")
)

LAYOUT_FOOTER_RATIO = float(
    os.getenv("LAYOUT_FOOTER_RATIO", "0.10")
)

LAYOUT_REPEAT_RATIO = float(
    os.getenv("LAYOUT_REPEAT_RATIO", "0.30")
)

LAYOUT_MIN_REPEAT_PAGES = int(
    os.getenv("LAYOUT_MIN_REPEAT_PAGES", "3")
)

CAPTION_MAX_DISTANCE = float(
    os.getenv("CAPTION_MAX_DISTANCE", "100")
)

CAPTION_MIN_SCORE = float(
    os.getenv("CAPTION_MIN_SCORE", "0.50")
)

CAPTION_MIN_HORIZONTAL_OVERLAP = float(
    os.getenv("CAPTION_MIN_HORIZONTAL_OVERLAP", "0.30")
)

OCR_IMAGE_MIN_OVERLAP = float(
    os.getenv("OCR_IMAGE_MIN_OVERLAP", "0.50")
)