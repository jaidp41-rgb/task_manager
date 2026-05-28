import json
import csv
import logging
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime

from models import Task
from config import EXPORT_DIR
from exceptions import FileOperationError, InvalidDataError

logger = logging.getLogger(__name__)


class FileHandler:
    """Handles import/export of tasks to various file formats."""

    SUPPORTED_FORMATS = ("json", "csv")

    def __init__(self, export_dir: Path = EXPORT_DIR):
        self._export_dir = export_dir
        self._export_dir.mkdir(parents=True, exist_ok=True)

    def _generate_filename(self, fmt: str) -> Path:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self._export_dir / f"tasks_export_{timestamp}.{fmt}"

    # ─── JSON ─────────────────────────────────────────────
    def export_json(self, tasks: List[Task]) -> Path:
        filepath = self._generate_filename("json")
        data = [task.to_dict() for task in tasks]
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except (OSError, TypeError) as e:
            raise FileOperationError(f"JSON export failed: {e}") from e
        logger.info("Exported %d tasks → %s", len(tasks), filepath)
        return filepath

    def import_json(self, filepath: Path) -> List[Task]:
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            raise FileOperationError(f"JSON import failed: {e}") from e

        if not isinstance(data, list):
            raise InvalidDataError("JSON root must be a list of task objects.")

        tasks = []
        for idx, item in enumerate(data):
            try:
                tasks.append(Task.from_dict(item))
            except Exception as e:
                raise InvalidDataError(f"Invalid task at index {idx}: {e}") from e
        logger.info("Imported %d tasks ← %s", len(tasks), filepath)
        return tasks

    # ─── CSV ──────────────────────────────────────────────
    def export_csv(self, tasks: List[Task]) -> Path:
        filepath = self._generate_filename("csv")
        headers = [
            "id", "title", "description", "priority", "status",
            "tags", "created_at", "updated_at", "due_date", "completed_at"
        ]
        try:
            with open(filepath, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=headers)
                writer.writeheader()
                for task in tasks:
                    row = task.to_dict()
                    row["tags"] = "|".join(row["tags"])
                    writer.writerow(row)
        except OSError as e:
            raise FileOperationError(f"CSV export failed: {e}") from e
        logger.info("Exported %d tasks → %s", len(tasks), filepath)
        return filepath

    def import_csv(self, filepath: Path) -> List[Task]:
        tasks = []
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for idx, row in enumerate(reader):
                    row["tags"] = row.get("tags", "").split("|") if row.get("tags") else []
                    # Convert empty strings to None for optional datetime fields
                    for key in ("due_date", "completed_at"):
                        row[key] = row[key] if row.get(key) else None
                    # CSV reads everything as strings — id might be empty for new imports
                    if row.get("id") in ("", None):
                        del row["id"]
                    try:
                        tasks.append(Task.from_dict(row))
                    except Exception as e:
                        raise InvalidDataError(f"Invalid task at row {idx + 2}: {e}") from e
        except OSError as e:
            raise FileOperationError(f"CSV import failed: {e}") from e
        logger.info("Imported %d tasks ← %s", len(tasks), filepath)
        return tasks

    # ─── Generic ──────────────────────────────────────────
    def export_tasks(self, tasks: List[Task], fmt: str = "json") -> Path:
        if fmt not in self.SUPPORTED_FORMATS:
            raise FileOperationError(f"Unsupported format '{fmt}'. Use: {self.SUPPORTED_FORMATS}")
        handler = getattr(self, f"export_{fmt}")
        return handler(tasks)

    def import_tasks(self, filepath: Path) -> List[Task]:
        suffix = filepath.suffix.lstrip(".")
        if suffix not in self.SUPPORTED_FORMATS:
            raise FileOperationError(f"Unsupported format '.{suffix}'. Use: {self.SUPPORTED_FORMATS}")
        handler = getattr(self, f"import_{suffix}")
        return handler(filepath)

    def list_exports(self) -> List[Path]:
        return sorted(self._export_dir.glob("tasks_export_*"), reverse=True)