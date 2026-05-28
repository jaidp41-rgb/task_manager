import sqlite3
import logging
from contextlib import contextmanager
from typing import Optional, List

from config import DB_PATH, DB_POOL_SIZE
from models import Task, Priority, Status
from exceptions import DatabaseError, TaskNotFoundError

logger = logging.getLogger(__name__)


class DatabaseConnection:
    """Thread-local connection manager with context manager support."""

    _instance: Optional["DatabaseConnection"] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, db_path: str = DB_PATH):
        if not hasattr(self, "_initialized"):
            self._db_path = db_path
            self._initialized = True
            logger.info("DatabaseConnection singleton initialized → %s", db_path)

    @contextmanager
    def get_cursor(self):
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            cursor = conn.cursor()
            yield cursor
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error("DB transaction rolled back: %s", e)
            raise DatabaseError(f"Database operation failed: {e}") from e
        finally:
            conn.close()


class TaskRepository:
    """Data-access layer — all SQL lives here, nowhere else."""

    CREATE_TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL UNIQUE,
        description TEXT NOT NULL DEFAULT '',
        priority TEXT NOT NULL DEFAULT 'medium',
        status TEXT NOT NULL DEFAULT 'todo',
        tags TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        due_date TEXT,
        completed_at TEXT
    );
    """

    INSERT_SQL = """
    INSERT INTO tasks (title, description, priority, status, tags, created_at, updated_at, due_date, completed_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    UPDATE_SQL = """
    UPDATE tasks SET title=?, description=?, priority=?, status=?, tags=?,
                     updated_at=?, due_date=?, completed_at=?
    WHERE id=?
    """

    def __init__(self, db: Optional[DatabaseConnection] = None):
        self._db = db or DatabaseConnection()
        self._ensure_schema()

    def _ensure_schema(self):
        with self._db.get_cursor() as cur:
            cur.execute(self.CREATE_TABLE_SQL)
        logger.info("Schema ensured.")

    def _row_to_task(self, row: sqlite3.Row) -> Task:
        import json
        data = dict(row)
        data["tags"] = json.loads(data["tags"])
        data["priority"] = data["priority"]
        data["status"] = data["status"]
        return Task.from_dict(data)

    # ─── CRUD ─────────────────────────────────────────────
    def create(self, task: Task) -> Task:
        import json
        with self._db.get_cursor() as cur:
            cur.execute(
                self.INSERT_SQL,
                (
                    task.title,
                    task.description,
                    task.priority.value,
                    task.status.value,
                    json.dumps(task.tags),
                    task.created_at.isoformat(),
                    task.updated_at.isoformat(),
                    task.due_date.isoformat() if task.due_date else None,
                    task.completed_at.isoformat() if task.completed_at else None,
                ),
            )
            task_id = cur.lastrowid
        logger.info("Created task id=%d title='%s'", task_id, task.title)
        # Fetch back to get DB-assigned values
        return self.get_by_id(task_id)

    def get_by_id(self, task_id: int) -> Task:
        with self._db.get_cursor() as cur:
            cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            row = cur.fetchone()
        if row is None:
            raise TaskNotFoundError(task_id)
        return self._row_to_task(row)

    def get_all(
        self,
        status: Optional[Status] = None,
        priority: Optional[Priority] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Task]:
        query = "SELECT * FROM tasks WHERE 1=1"
        params: list = []

        if status:
            query += " AND status = ?"
            params.append(status.value)
        if priority:
            query += " AND priority = ?"
            params.append(priority.value)

        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self._db.get_cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
        return [self._row_to_task(row) for row in rows]

    def update(self, task: Task) -> Task:
        import json
        if task.id is None:
            raise TaskNotFoundError(None)

        with self._db.get_cursor() as cur:
            cur.execute(
                self.UPDATE_SQL,
                (
                    task.title,
                    task.description,
                    task.priority.value,
                    task.status.value,
                    json.dumps(task.tags),
                    task.updated_at.isoformat(),
                    task.due_date.isoformat() if task.due_date else None,
                    task.completed_at.isoformat() if task.completed_at else None,
                    task.id,
                ),
            )
            if cur.rowcount == 0:
                raise TaskNotFoundError(task.id)
        logger.info("Updated task id=%d", task.id)
        return self.get_by_id(task.id)

    def delete(self, task_id: int) -> bool:
        with self._db.get_cursor() as cur:
            cur.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            deleted = cur.rowcount > 0
        if deleted:
            logger.info("Deleted task id=%d", task_id)
        return deleted

    def count(self, status: Optional[Status] = None) -> int:
        query = "SELECT COUNT(*) FROM tasks"
        params: list = []
        if status:
            query += " WHERE status = ?"
            params.append(status.value)
        with self._db.get_cursor() as cur:
            cur.execute(query, params)
            return cur.fetchone()[0]

    def search(self, keyword: str) -> List[Task]:
        like = f"%{keyword}%"
        with self._db.get_cursor() as cur:
            cur.execute(
                "SELECT * FROM tasks WHERE title LIKE ? OR description LIKE ? ORDER BY updated_at DESC",
                (like, like),
            )
            rows = cur.fetchall()
        return [self._row_to_task(row) for row in rows]