#!/usr/bin/env python3
"""
Task Manager — Production-level CLI application
OOP · File Handling · Database · Memory Cache
"""

import logging
import sys
import argparse
from datetime import datetime
from typing import Optional, List

from config import LOG_LEVEL, LOG_FORMAT
from models import Task, Priority, Status
from database import TaskRepository
from cache import cache
from file_handler import FileHandler
from exceptions import TaskManagerError, TaskNotFoundError

# ─── Logging Setup ────────────────────────────────────────
logging.basicConfig(level=LOG_LEVEL, format=LOG_FORMAT)
logger = logging.getLogger("task_manager")


class TaskManagerService:
    """
    Business logic layer.
    Orchestrates between Repository, Cache, and FileHandler.
    No SQL, no file I/O directly — only coordination.
    """

    def __init__(self):
        self._repo = TaskRepository()
        self._file_handler = FileHandler()

    # ─── Create ───────────────────────────────────────────
    def create_task(
        self,
        title: str,
        description: str = "",
        priority: str = "medium",
        tags: Optional[List[str]] = None,
        due_date: Optional[str] = None,
    ) -> Task:
        task = Task(
            title=title,
            description=description,
            priority=Priority.from_string(priority),
            tags=tags or [],
            due_date=datetime.fromisoformat(due_date) if due_date else None,
        )
        created = self._repo.create(task)
        cache.set(f"task:{created.id}", created)
        cache.invalidate_pattern("tasks:list")
        return created

    # ─── Read ─────────────────────────────────────────────
    def get_task(self, task_id: int) -> Task:
        cached = cache.get(f"task:{task_id}")
        if cached:
            return cached
        task = self._repo.get_by_id(task_id)
        cache.set(f"task:{task_id}", task)
        return task

    def list_tasks(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Task]:
        cache_key = f"tasks:list:{status}:{priority}:{limit}:{offset}"
        cached = cache.get(cache_key)
        if cached:
            return cached
        tasks = self._repo.get_all(
            status=Status.from_string(status) if status else None,
            priority=Priority.from_string(priority) if priority else None,
            limit=limit,
            offset=offset,
        )
        cache.set(cache_key, tasks)
        return tasks

    def search_tasks(self, keyword: str) -> List[Task]:
        return self._repo.search(keyword)

    # ─── Update ───────────────────────────────────────────
    def update_task(
        self,
        task_id: int,
        title: Optional[str] = None,
        description: Optional[str] = None,
        priority: Optional[str] = None,
        status: Optional[str] = None,
        add_tags: Optional[List[str]] = None,
        remove_tags: Optional[List[str]] = None,
        due_date: Optional[str] = None,
    ) -> Task:
        task = self.get_task(task_id)
        if title is not None:
            task.title = title
        if description is not None:
            task.description = description
        if priority is not None:
            task.priority = Priority.from_string(priority)
        if status is not None:
            task.status = Status.from_string(status)
        if due_date is not None:
            task.due_date = datetime.fromisoformat(due_date)
        if add_tags:
            for t in add_tags:
                task.add_tag(t)
        if remove_tags:
            for t in remove_tags:
                task.remove_tag(t)

        updated = self._repo.update(task)
        cache.set(f"task:{task_id}", updated)
        cache.invalidate_pattern("tasks:list")
        return updated

    def mark_done(self, task_id: int) -> Task:
        return self.update_task(task_id, status="done")

    def archive_task(self, task_id: int) -> Task:
        return self.update_task(task_id, status="archived")

    # ─── Delete ───────────────────────────────────────────
    def delete_task(self, task_id: int) -> bool:
        result = self._repo.delete(task_id)
        if result:
            cache.invalidate(f"task:{task_id}")
            cache.invalidate_pattern("tasks:list")
        return result

    # ─── File Operations ──────────────────────────────────
    def export_tasks(self, fmt: str = "json", status: Optional[str] = None) -> str:
        tasks = self._repo.get_all(
            status=Status.from_string(status) if status else None,
            limit=10000,
        )
        if not tasks:
            return "No tasks to export."
        filepath = self._file_handler.export_tasks(tasks, fmt=fmt)
        return f"Exported {len(tasks)} tasks → {filepath}"

    def import_tasks(self, filepath: str) -> str:
        path = __import__("pathlib").Path(filepath)
        tasks = self._file_handler.import_tasks(path)
        created_count = 0
        for task in tasks:
            try:
                self._repo.create(task)
                created_count += 1
            except TaskManagerError:
                logger.warning("Skipped duplicate task: %s", task.title)
        cache.invalidate_pattern("tasks:list")
        return f"Imported {created_count}/{len(tasks)} tasks from {path.name}"

    # ─── Stats ────────────────────────────────────────────
    def stats(self) -> dict:
        total = self._repo.count()
        by_status = {}
        for s in Status:
            by_status[s.value] = self._repo.count(status=s)
        cache_stats = cache.stats()
        return {"total": total, "by_status": by_status, "cache": cache_stats}


# ═════════════════════════════════════════════════════════
#  CLI
# ═════════════════════════════════════════════════════════

def _print_tasks(tasks: List[Task]):
    if not tasks:
        print("  (no tasks found)")
        return
    for t in tasks:
        overdue = " ⚠️ OVERDUE" if t.is_overdue() else ""
        tags_str = ", ".join(t.tags) if t.tags else "-"
        print(f"  [{t.id}] {t.title}  |  {t.status.value}  |  {t.priority.value}  |  tags: {tags_str}{overdue}")
        if t.description:
            print(f"      → {t.description[:80]}")
    print(f"  ── Showing {len(tasks)} task(s)")


def main():
    parser = argparse.ArgumentParser(prog="task_manager", description="Production Task Manager CLI")
    sub = parser.add_subparsers(dest="command")

    # ── add ────────────────────────────────────────────
    p_add = sub.add_parser("add", help="Create a new task")
    p_add.add_argument("title")
    p_add.add_argument("-d", "--description", default="")
    p_add.add_argument("-p", "--priority", choices=["low", "medium", "high", "critical"], default="medium")
    p_add.add_argument("-t", "--tags", nargs="*", default=[])
    p_add.add_argument("--due", help="Due date (ISO format: YYYY-MM-DD)")

    # ── list ───────────────────────────────────────────
    p_list = sub.add_parser("list", help="List tasks")
    p_list.add_argument("-s", "--status", choices=["todo", "in_progress", "done", "archived"])
    p_list.add_argument("-p", "--priority", choices=["low", "medium", "high", "critical"])
    p_list.add_argument("--limit", type=int, default=20)
    p_list.add_argument("--offset", type=int, default=0)

    # ── get ────────────────────────────────────────────
    p_get = sub.add_parser("get", help="Get task by ID")
    p_get.add_argument("id", type=int)

    # ── update ─────────────────────────────────────────
    p_upd = sub.add_parser("update", help="Update a task")
    p_upd.add_argument("id", type=int)
    p_upd.add_argument("--title")
    p_upd.add_argument("-d", "--description")
    p_upd.add_argument("-p", "--priority", choices=["low", "medium", "high", "critical"])
    p_upd.add_argument("-s", "--status", choices=["todo", "in_progress", "done", "archived"])
    p_upd.add_argument("--add-tags", nargs="*", default=[])
    p_upd.add_argument("--remove-tags", nargs="*", default=[])
    p_upd.add_argument("--due", help="Due date (ISO format)")

    # ── done ───────────────────────────────────────────
    p_done = sub.add_parser("done", help="Mark task as done")
    p_done.add_argument("id", type=int)

    # ── archive ────────────────────────────────────────
    p_arch = sub.add_parser("archive", help="Archive a task")
    p_arch.add_argument("id", type=int)

    # ── delete ─────────────────────────────────────────
    p_del = sub.add_parser("delete", help="Delete a task")
    p_del.add_argument("id", type=int)

    # ── search ─────────────────────────────────────────
    p_search = sub.add_parser("search", help="Search tasks by keyword")
    p_search.add_argument("keyword")

    # ── export ─────────────────────────────────────────
    p_export = sub.add_parser("export", help="Export tasks to file")
    p_export.add_argument("-f", "--format", choices=["json", "csv"], default="json")
    p_export.add_argument("-s", "--status", choices=["todo", "in_progress", "done", "archived"])

    # ── import ─────────────────────────────────────────
    p_import = sub.add_parser("import", help="Import tasks from file")
    p_import.add_argument("filepath")

    # ── stats ──────────────────────────────────────────
    sub.add_parser("stats", help="Show statistics")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    service = TaskManagerService()

    try:
        if args.command == "add":
            task = service.create_task(
                title=args.title,
                description=args.description,
                priority=args.priority,
                tags=args.tags,
                due_date=args.due,
            )
            print(f"✅ Created: {task}")

        elif args.command == "list":
            tasks = service.list_tasks(
                status=args.status,
                priority=args.priority,
                limit=args.limit,
                offset=args.offset,
            )
            _print_tasks(tasks)

        elif args.command == "get":
            task = service.get_task(args.id)
            print(f"📋 {task}")
            for k, v in task.to_dict().items():
                print(f"   {k}: {v}")

        elif args.command == "update":
            task = service.update_task(
                task_id=args.id,
                title=args.title,
                description=args.description,
                priority=args.priority,
                status=args.status,
                add_tags=args.add_tags,
                remove_tags=args.remove_tags,
                due_date=args.due,
            )
            print(f"✏️  Updated: {task}")

        elif args.command == "done":
            task = service.mark_done(args.id)
            print(f"✅ Done: {task}")

        elif args.command == "archive":
            task = service.archive_task(args.id)
            print(f"📦 Archived: {task}")

        elif args.command == "delete":
            deleted = service.delete_task(args.id)
            print(f"🗑️  Deleted task {args.id}" if deleted else f"❌ Task {args.id} not found")

        elif args.command == "search":
            tasks = service.search_tasks(args.keyword)
            print(f"🔍 Results for '{args.keyword}':")
            _print_tasks(tasks)

        elif args.command == "export":
            result = service.export_tasks(fmt=args.format, status=args.status)
            print(f"📤 {result}")

        elif args.command == "import":
            result = service.import_tasks(args.filepath)
            print(f"📥 {result}")

        elif args.command == "stats":
            s = service.stats()
            print("📊 Statistics:")
            print(f"   Total tasks: {s['total']}")
            for status_val, count in s["by_status"].items():
                print(f"   {status_val}: {count}")
            print(f"   Cache: {s['cache']}")

    except TaskManagerError as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    except Exception as e:
        logger.exception("Unexpected error")
        print(f"💥 Unexpected error: {e}")
        sys.exit(2)


if __name__ == "__main__":
    main()