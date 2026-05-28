from __future__ import annotations
import uuid
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class Priority(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @classmethod
    def from_string(cls, value: str) -> "Priority":
        try:
            return cls(value.lower())
        except ValueError:
            raise ValueError(
                f"Invalid priority '{value}'. Choose from: {[p.value for p in cls]}"
            )


class Status(Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    ARCHIVED = "archived"

    @classmethod
    def from_string(cls, value: str) -> "Status":
        try:
            return cls(value.lower())
        except ValueError:
            raise ValueError(
                f"Invalid status '{value}'. Choose from: {[s.value for s in cls]}"
            )


class Task:
    """Core domain model representing a single task."""

    __slots__ = (
        "_id", "_title", "_description", "_priority", "_status",
        "_tags", "_created_at", "_updated_at", "_due_date", "_completed_at"
    )

    def __init__(
        self,
        title: str,
        description: str = "",
        priority: Priority = Priority.MEDIUM,
        status: Status = Status.TODO,
        tags: Optional[list[str]] = None,
        due_date: Optional[datetime] = None,
        task_id: Optional[int] = None,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
    ):
        self._id = task_id
        self._title = title.strip()
        self._description = description.strip()
        self._priority = priority
        self._status = status
        self._tags = tags or []
        self._created_at = created_at or datetime.now()
        self._updated_at = updated_at or datetime.now()
        self._due_date = due_date
        self._completed_at = completed_at

        self._validate()

    def _validate(self):
        if not self._title:
            raise ValueError("Task title cannot be empty.")
        if len(self._title) > 200:
            raise ValueError("Task title cannot exceed 200 characters.")

    # ─── Properties ───────────────────────────────────────
    @property
    def id(self) -> Optional[int]:
        return self._id

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value: str):
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be empty.")
        self._title = value
        self._touch()

    @property
    def description(self) -> str:
        return self._description

    @description.setter
    def description(self, value: str):
        self._description = value.strip()
        self._touch()

    @property
    def priority(self) -> Priority:
        return self._priority

    @priority.setter
    def priority(self, value: Priority):
        self._priority = value
        self._touch()

    @property
    def status(self) -> Status:
        return self._status

    @status.setter
    def status(self, value: Status):
        if value == Status.DONE and self._status != Status.DONE:
            self._completed_at = datetime.now()
        self._status = value
        self._touch()

    @property
    def tags(self) -> list[str]:
        return self._tags

    @tags.setter
    def tags(self, value: list[str]):
        self._tags = list(set(value))  # deduplicate
        self._touch()

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def updated_at(self) -> datetime:
        return self._updated_at

    @property
    def due_date(self) -> Optional[datetime]:
        return self._due_date

    @due_date.setter
    def due_date(self, value: Optional[datetime]):
        self._due_date = value
        self._touch()

    @property
    def completed_at(self) -> Optional[datetime]:
        return self._completed_at

    # ─── Helpers ──────────────────────────────────────────
    def _touch(self):
        self._updated_at = datetime.now()

    def add_tag(self, tag: str):
        tag = tag.strip().lower()
        if tag and tag not in self._tags:
            self._tags.append(tag)
            self._touch()

    def remove_tag(self, tag: str):
        tag = tag.strip().lower()
        if tag in self._tags:
            self._tags.remove(tag)
            self._touch()

    def is_overdue(self) -> bool:
        if self._due_date and self._status != Status.DONE:
            return datetime.now() > self._due_date
        return False

    def mark_done(self):
        self.status = Status.DONE

    def archive(self):
        self.status = Status.ARCHIVED

    # ─── Serialization ───────────────────────────────────
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self._id,
            "title": self._title,
            "description": self._description,
            "priority": self._priority.value,
            "status": self._status.value,
            "tags": self._tags,
            "created_at": self._created_at.isoformat(),
            "updated_at": self._updated_at.isoformat(),
            "due_date": self._due_date.isoformat() if self._due_date else None,
            "completed_at": self._completed_at.isoformat() if self._completed_at else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Task":
        return cls(
            task_id=data.get("id"),
            title=data["title"],
            description=data.get("description", ""),
            priority=Priority.from_string(data["priority"]),
            status=Status.from_string(data["status"]),
            tags=data.get("tags", []),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else None,
            updated_at=datetime.fromisoformat(data["updated_at"]) if data.get("updated_at") else None,
            due_date=datetime.fromisoformat(data["due_date"]) if data.get("due_date") else None,
            completed_at=datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None,
        )

    def __repr__(self):
        return f"Task(id={self._id}, title='{self._title}', status={self._status.value}, priority={self._priority.value})"

    def __eq__(self, other):
        if not isinstance(other, Task):
            return NotImplemented
        return self._id == other._id

    def __hash__(self):
        return hash(self._id)