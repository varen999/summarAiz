import os
from pathlib import Path
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR.parent / ".env")
APP_NAME = os.getenv("APP_NAME", "summarAIz")
UPLOAD_DIR = BASE_DIR / "uploads"
EXPORT_DIR = BASE_DIR / "exports"
UPLOAD_DIR.mkdir(exist_ok=True)
EXPORT_DIR.mkdir(exist_ok=True)
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "50"))
USE_BART = os.getenv("USE_BART", "1").lower() in ("1", "true", "yes")
BART_MODEL = os.getenv("BART_MODEL", "facebook/bart-large-cnn")
BART_DEVICE = os.getenv("BART_DEVICE", "auto").lower()
ALLOW_EXTRACTIVE_FALLBACK = os.getenv("ALLOW_EXTRACTIVE_FALLBACK", "0").lower() in ("1", "true", "yes")
DB_PATH = BASE_DIR / "summaraiz.db"
