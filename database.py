import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from config import DB_PATH, PROJECTS_DIR, UPLOADS_DIR
from services.build_runner import stop_active_preview

try:
    from config import EXPORTS_DIR  # type: ignore[attr-defined]
except ImportError:
    EXPORTS_DIR = Path(DB_PATH).resolve().parent / "exports"


def _connect() -> sqlite3.Connection:
    db_file = Path(DB_PATH)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                idea_text TEXT NOT NULL,
                feasibility_json TEXT,
                blueprint_json TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS project_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                version_number INTEGER NOT NULL,
                parent_version INTEGER,
                change_request TEXT,
                workspace_path TEXT NOT NULL,
                build_status TEXT NOT NULL,
                test_summary TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id)
            )
            """
        )
        conn.commit()


def create_project(title: str, idea_text: str) -> int:
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO projects (title, idea_text, created_at) VALUES (?, ?, ?)",
            (title, idea_text, now),
        )
        conn.commit()
        return int(cur.lastrowid)


def update_project_plan(
    project_id: int,
    title: str,
    feasibility_json: str,
    blueprint_json: str,
) -> None:
    with _connect() as conn:
        conn.execute(
            """
            UPDATE projects
            SET title = ?, feasibility_json = ?, blueprint_json = ?
            WHERE id = ?
            """,
            (title, feasibility_json, blueprint_json, project_id),
        )
        conn.commit()


def add_version(
    project_id: int,
    version_number: int,
    workspace_path: str,
    build_status: str,
    test_summary: str = "",
    parent_version: Optional[int] = None,
    change_request: Optional[str] = None,
) -> int:
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO project_versions (
                project_id, version_number, parent_version, change_request,
                workspace_path, build_status, test_summary, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                version_number,
                parent_version,
                change_request,
                workspace_path,
                build_status,
                test_summary,
                now,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def _reset_dir(folder: Path) -> None:
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True, exist_ok=True)


def clear_all_data() -> None:
    stop_active_preview()

    for folder in (PROJECTS_DIR, UPLOADS_DIR, EXPORTS_DIR):
        _reset_dir(Path(folder))

    db_file = Path(DB_PATH)
    if db_file.exists():
        with sqlite3.connect(db_file) as conn:
            cur = conn.cursor()
            tables = [
                r[0]
                for r in cur.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
            ]
            for table in tables:
                cur.execute(f"DELETE FROM {table}")
            conn.commit()

    init_db()