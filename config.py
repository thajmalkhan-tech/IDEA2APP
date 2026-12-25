import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
WORKSPACE_DIR = BASE_DIR / "workspace"
PROJECTS_DIR = WORKSPACE_DIR / "projects"
UPLOADS_DIR = WORKSPACE_DIR / "uploads"
DB_PATH = WORKSPACE_DIR / "idea2app.db"

for _d in (WORKSPACE_DIR, PROJECTS_DIR, UPLOADS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip().removeprefix("models/")
_raw_fallbacks = os.getenv(
    "GEMINI_FALLBACK_MODELS",
    "gemini-3.5-flash,gemini-3.1-flash-lite,gemini-3.8-flash",
)
GEMINI_FALLBACK_MODELS = [
    m.strip().removeprefix("models/")
    for m in _raw_fallbacks.split(",")
    if m.strip()
]

DEFAULT_STACK = (
    "Python Flask backend, HTML/CSS/JavaScript frontend "
    "(Jinja2 templates in templates/ and assets in static/), and SQLite database."
)

SUPPORTED_STACK = (
    f"Default stack: {DEFAULT_STACK} "
    "Also supports user-requested stacks on demand (Java/Spring, Node/npm/React, Python, or static HTML/CSS/JS) "
    "for code generation, ZIP inspection, and redesigns."
)