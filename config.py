import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

# Database
DB_PATH = os.getenv("TASK_MANAGER_DB", str(BASE_DIR / "task_manager.db"))
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))

# File handling
EXPORT_DIR = BASE_DIR / "exports"
EXPORT_DIR.mkdir(exist_ok=True)

# Cache
CACHE_MAX_SIZE = int(os.getenv("CACHE_MAX_SIZE", "100"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL", "300"))

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"