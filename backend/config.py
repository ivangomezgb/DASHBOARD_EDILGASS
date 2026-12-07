import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

JWT_SECRET = os.getenv(
    "EDILGASS_JWT_SECRET",
    "edilgass-dev-secret-key-change-in-production-2026",
)
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24


def get_db_path() -> str:
    """Return the active SQLite database path dynamically (allows test isolation)."""
    return os.getenv("EDILGASS_DB_PATH", str(BASE_DIR / "edilgass.db"))
