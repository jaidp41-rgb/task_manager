# 🏗️ Task Manager CLI — Production-Grade Python Application

A robust, scalable, and highly performant Command-Line Interface (CLI) Task Manager built with core Python. This project is a definitive demonstration of **Layered Architecture**, **OOP principles**, **Memory Management**, **Database Persistence**, and **Safe File I/O** working together in a production-ready environment.

---

## 🌟 Core Philosophy

This isn't just a script; it's an enterprise-grade application structure shrunk into a CLI.
The core rule followed here is **Separation of Concerns (SoC)**. Database logic never leaks into business logic, file I/O is isolated, and memory management is abstracted.

---

## ✨ Key Features

* **Pure Python**: No external dependencies (uses only Python standard library).
* **Layered Architecture**: Service -> Repository -> DB/Cache/File separation.
* **OOP Best Practices**: `__slots__` for memory, properties for validation, class methods for constructors, Enums for constants.
* **Smart Memory Management**: Custom Thread-Safe LRU Cache with TTL (Time-To-Live) and pattern-based invalidation.
* **ACID Compliant Database**: SQLite with WAL mode, Context Managers for safe connections, and the Repository Pattern.
* **Resilient File Handling**: Context managers for safe JSON/CSV Import/Export with schema validation.
* **Custom Exception Hierarchy**: Graceful error handling without crashing the app.

---

## 📂 Project Structure & Responsibility

```text
task_manager/
├── app.py             # 🧠 The Brain: CLI interface & Service Layer (Orchestration)
├── models.py          # 🏗️ The Blueprint: OOP classes, Enums, Validation
├── database.py        # 🗄️ The Vault: SQLite connection, CRUD, SQL queries
├── cache.py           # ⚡ The Speed: LRU Cache, TTL, Thread-safety
├── file_handler.py    # 📂 The Courier: JSON/CSV reading, writing, parsing
├── exceptions.py      # 🚨 The Guard: Custom exception classes
├── config.py          # ⚙️ The Settings: Centralized constants & env vars
└── exports/           # 📁 Auto-created folder for exported files
```

---

## 🚀 Quick Start

### 1. Prerequisites

* Python 3.10+ (for modern type hints and `match` syntax support)

### 2. Setup

```bash
# Clone or create the project directory
mkdir task_manager && cd task_manager

# (Paste all the python files into this directory)

# Make the app executable (Linux/Mac)
chmod +x app.py
```

### 3. Run

```bash
# Create a task
python app.py add "Build API" -p high -t backend api --due 2025-08-01

# List tasks
python app.py list

# Mark as done
python app.py done 1

# Export to JSON
python app.py export -f json
```

---

## 🧠 Deep Dive: Architecture & Line-by-Line Implementation

### 1. The Model Layer (`models.py`)

**Goal**: Create self-contained, validated data objects that are memory-efficient.

* **`__slots__`**: Instead of a dynamic `__dict__` for every object, we define fixed attributes. This **saves up to 40–50% memory** when creating thousands of tasks.
* **Enums (`Priority`, `Status`)**: We eliminate "stringly-typed" data. You can't pass `priority="urgnt"`; it will throw a `ValueError`.
* **`@property` setters**: Validation happens at the boundary. If you try `task.title = "   "`, it strips whitespace and raises `ValueError` if empty, ensuring database integrity.
* **`_touch()` method**: A private method that auto-updates the `updated_at` timestamp whenever a property changes.
* **`to_dict()` / `from_dict()`**: The serialization bridge. This allows the object to be cleanly converted to JSON/CSV or reconstructed from a database row.

### 2. The Database Layer (`database.py`)

**Goal**: Safe, transactional persistence without leaking SQL into the rest of the app.

* **Singleton Pattern (`DatabaseConnection`)**: We ensure only one instance of the connection manager exists. It uses `__new__` to enforce this.
* **Context Manager (`get_cursor`)**: The `with self._db.get_cursor() as cur:` block is critical. It guarantees:

  * `commit()` on success.
  * `rollback()` on exception (preserving ACID properties).
  * `close()` in the `finally` block (preventing connection leaks).
* **PRAGMA Settings**: `journal_mode=WAL` allows concurrent reads/writes without locking the database file. `foreign_keys=ON` enforces relational integrity.
* **Repository Pattern (`TaskRepository`)**: All raw SQL lives here. If we migrate from SQLite to PostgreSQL tomorrow, only this file changes. The Service layer doesn't even know what SQL is.

### 3. The Memory Layer (`cache.py`)

**Goal**: Reduce database I/O by keeping frequently accessed data in RAM, with strict memory limits.

* **`OrderedDict`**: The backbone of the LRU (Least Recently Used) cache. When `get()` is called, `move_to_end(key)` pushes the item to the back (most recently used). When full, `popitem(last=False)` removes the front item (least recently used).
* **TTL (Time To Live) (`_CacheEntry`)**: We use `time.monotonic()` (which cannot go backwards like system time can) to set an expiry. Stale data is automatically treated as a cache miss.
* **Thread Safety (`threading.Lock`)**: If the app scales to a web server with multiple threads, `with self._lock:` ensures no race conditions corrupt the dictionary during read/write.
* **Invalidation (`invalidate_pattern`)**: When a task is updated, we can't just delete `task:1`. We must also delete `tasks:list:*` because the lists now contain stale data. This pattern-matching deletion keeps the cache consistent.

### 4. The File Handling Layer (`file_handler.py`)

**Goal**: Safely parse external files and export data without corrupting the application state.

* **Context Managers (`with open(...)`)**: Ensures file handles are closed even if a disk error occurs mid-write.
* **Encoding Safety (`encoding="utf-8"`)**: Hardcoded to prevent `UnicodeDecodeError` when importing files from different OS environments.
* **Defensive Parsing**: During `import_csv()`, empty strings for dates are explicitly converted to `None` before passing to the model, preventing `ValueError` from `datetime.fromisoformat()`.
* **Atomic Exports**: Data is prepared entirely in memory as a list of dicts first, then written to the file. This prevents half-written files if an error occurs.

### 5. The Service Layer (`app.py` - `TaskManagerService`)

**Goal**: The orchestrator. It knows *what* needs to be done, but not *how*.

Look at the `create_task` method:

1. It creates the `Task` object (OOP).
2. It tells the repository to save it (Database).
3. It populates the cache with the new task (`cache.set`).
4. It invalidates list caches (`cache.invalidate_pattern`).

The Service layer coordinates the Repository, Cache, and File Handler like a conductor leading an orchestra.

### 6. Exception Handling (`exceptions.py`)

**Goal**: Meaningful errors that don't expose internal stack traces to the end-user.

We use a hierarchy: `TaskManagerError` -> `TaskNotFoundError` / `DatabaseError`.

In `app.py`, we catch `TaskManagerError`. This means if the database is down, or a file is missing, or a task isn't found, the CLI prints a clean:

```text
❌ Error: Task with ID 99 not found.
```

instead of vomiting 50 lines of Python traceback.

---

## ⚙️ Configuration (`config.py`)

All magic numbers and settings are centralized here using `os.getenv` with fallback defaults.

| Variable            | Default             | Purpose                       |
| ------------------- | ------------------- | ----------------------------- |
| `DB_PATH`           | `./task_manager.db` | SQLite database location      |
| `CACHE_MAX_SIZE`    | `100`               | Maximum items in LRU cache    |
| `CACHE_TTL_SECONDS` | `300`               | Cache expiry time (5 minutes) |
| `EXPORT_DIR`        | `./exports`         | Directory for generated files |

---

## 📟 CLI Commands Reference

| Command   | Flags / Arguments                                                | Description                          |
| --------- | ---------------------------------------------------------------- | ------------------------------------ |
| `add`     | `title`, `-d` desc, `-p` priority, `-t` tags, `--due` date       | Create a new task                    |
| `list`    | `-s` status, `-p` priority, `--limit`, `--offset`                | List tasks with filters              |
| `get`     | `id`                                                             | Get detailed view of a specific task |
| `update`  | `id`, `--title`, `-d`, `-p`, `-s`, `--add-tags`, `--remove-tags` | Update task fields                   |
| `done`    | `id`                                                             | Mark task as done                    |
| `archive` | `id`                                                             | Move task to archive                 |
| `delete`  | `id`                                                             | Permanently delete a task            |
| `search`  | `keyword`                                                        | Search title/description by keyword  |
| `export`  | `-f` json/csv, `-s` status                                       | Export tasks to file                 |
| `import`  | `filepath`                                                       | Import tasks from a JSON/CSV file    |
| `stats`   | *none*                                                           | Show DB counts and Cache hit rates   |

---

## 🔄 The Complete Data Flow

### What happens when you type:

```bash
python app.py add "Fix Bug" -p high
```

1. **CLI Parsing**: `argparse` validates the syntax and extracts `title="Fix Bug"`, `priority="high"`.
2. **Service Layer**: `TaskManagerService.create_task()` is called.
3. **OOP Validation**: A `Task` object is instantiated. Enums validate `high`. The object is locked in memory.
4. **Persistence**: Service calls `TaskRepository.create()`. A parameterized SQL `INSERT` executes inside a `with` transaction block. The DB assigns an `id` (e.g., 1).
5. **Memory Sync**: Service calls `cache.set("task:1", task)`. The object is now in RAM. Service calls `cache.invalidate_pattern("tasks:list")` to ensure the next `list` call hits the DB for fresh data.
6. **CLI Output**: Service returns the task to `app.py`, which prints:

```text
✅ Created: Task(id=1, ...)
```

---

## 🛡️ Best Practices Followed

* **No `SELECT *` Anti-Patterns**: We explicitly name columns in SQL.
* **Parameterized Queries**: Prevents SQL Injection.
* **No Global State**: Dependencies are injected (e.g., `TaskRepository(db=DatabaseConnection())`).
* **Immutability where possible**: `created_at` is set once, `updated_at` auto-modifies via `_touch()`.
* **Idempotent Operations**: Running `export` multiple times creates timestamped files instead of overwriting data.

---

## 📜 License

This project is open-source and available under the MIT License. Built for learning, scaling, and shipping.
