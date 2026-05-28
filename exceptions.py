class TaskManagerError(Exception):
    """Base exception for the application."""
    pass

class TaskNotFoundError(TaskManagerError):
    def __init__(self, task_id: int):
        super().__init__(f"Task with ID {task_id} not found.")
        self.task_id = task_id

class DuplicateTaskError(TaskManagerError):
    def __init__(self, title: str):
        super().__init__(f"Task with title '{title}' already exists.")
        self.title = title

class DatabaseError(TaskManagerError):
    pass

class FileOperationError(TaskManagerError):
    pass

class InvalidDataError(TaskManagerError):
    pass