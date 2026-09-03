import sqlite3
from pathlib import Path

from config import MEMORY_DIR


class Database:

    def __init__(self):
        self.path = (
            Path(MEMORY_DIR)
            / "pinky.db"
        )

        self.initialize()

    def connect(self):
        return sqlite3.connect(
            self.path
        )

    def initialize(self):
        with self.connect() as db:

            db.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            db.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            db.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            db.execute(
                """
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            db.commit()

    def add_memory(
        self,
        category,
        content,
    ):
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO memories(
                    category,
                    content
                )
                VALUES (?, ?)
                """,
                (
                    category,
                    content,
                ),
            )

    def search_memories(
        self,
        query,
        limit=10,
    ):
        with self.connect() as db:
            return db.execute(
                """
                SELECT category, content, created_at
                FROM memories
                WHERE content LIKE ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (
                    f"%{query}%",
                    limit,
                ),
            ).fetchall()

    def add_conversation(
        self,
        role,
        content,
    ):
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO conversations(
                    role,
                    content
                )
                VALUES (?, ?)
                """,
                (
                    role,
                    content,
                ),
            )

    def recent_conversations(
        self,
        limit=20,
    ):
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT role, content
                FROM conversations
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return list(reversed(rows))

    def add_task(self, title):
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO tasks(title)
                VALUES (?)
                """,
                (title,),
            )

    def list_tasks(self):
        with self.connect() as db:
            return db.execute(
                """
                SELECT id, title, status
                FROM tasks
                ORDER BY id DESC
                """
            ).fetchall()

    def complete_task(self, task_id):
        with self.connect() as db:
            db.execute(
                """
                UPDATE tasks
                SET status='completed'
                WHERE id=?
                """,
                (task_id,),
            )

    def add_note(
        self,
        title,
        content,
    ):
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO notes(title, content)
                VALUES (?, ?)
                """,
                (
                    title,
                    content,
                ),
            )

    def list_notes(self):
        with self.connect() as db:
            return db.execute(
                """
                SELECT id, title, content
                FROM notes
                ORDER BY id DESC
                """
            ).fetchall()
