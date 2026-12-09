import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from enum import Enum
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator, model_validator


DATABASE_PATH = Path(
    os.environ.get("TASK_DATABASE_PATH", Path(__file__).with_name("tasks.db"))
)


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    ONGOING = "ONGOING"
    COMPLETED = "COMPLETED"


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_date_range(self) -> "TaskCreate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("End date must be on or after the start date")
        return self


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


class TaskResponse(BaseModel):
    id: int
    title: str
    status: TaskStatus
    start_date: date | None = None
    end_date: date | None = None


def connect_database() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    with connect_database() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 500),
                status TEXT NOT NULL
                    CHECK(status IN ('PENDING', 'ONGOING', 'COMPLETED')),
                start_date TEXT,
                end_date TEXT
            )
            """
        )
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(tasks)")
        }
        if "start_date" not in columns:
            connection.execute("ALTER TABLE tasks ADD COLUMN start_date TEXT")
        if "end_date" not in columns:
            connection.execute("ALTER TABLE tasks ADD COLUMN end_date TEXT")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    initialize_database()
    yield


app = FastAPI(title="Task Manager API", lifespan=lifespan)


@app.get("/", response_class=FileResponse, include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/create-task", response_model=TaskResponse, status_code=201)
def create_task(task: TaskCreate) -> TaskResponse:
    with connect_database() as connection:
        cursor = connection.execute(
            """
            INSERT INTO tasks (title, status, start_date, end_date)
            VALUES (?, ?, ?, ?)
            """,
            (
                task.title,
                TaskStatus.PENDING.value,
                task.start_date.isoformat() if task.start_date else None,
                task.end_date.isoformat() if task.end_date else None,
            ),
        )
        row = connection.execute(
            """
            SELECT id, title, status, start_date, end_date
            FROM tasks WHERE id = ?
            """,
            (cursor.lastrowid,),
        ).fetchone()
    return TaskResponse(**dict(row))


@app.patch("/modify-status/{task_id}", response_model=TaskResponse)
def modify_status(task_id: int, update: TaskStatusUpdate) -> TaskResponse:
    with connect_database() as connection:
        cursor = connection.execute(
            "UPDATE tasks SET status = ? WHERE id = ?",
            (update.status.value, task_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
        row = connection.execute(
            """
            SELECT id, title, status, start_date, end_date
            FROM tasks WHERE id = ?
            """,
            (task_id,),
        ).fetchone()
    return TaskResponse(**dict(row))


@app.delete("/delete-task/{task_id}", status_code=204)
def delete_task(task_id: int) -> None:
    with connect_database() as connection:
        cursor = connection.execute(
            "DELETE FROM tasks WHERE id = ? AND status = ?",
            (task_id, TaskStatus.PENDING.value),
        )
        if cursor.rowcount == 0:
            row = connection.execute(
                "SELECT status FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Task not found")
            raise HTTPException(
                status_code=409, detail="Only pending tasks can be deleted"
            )


@app.get("/list-tasks", response_model=list[TaskResponse])
def list_tasks() -> list[TaskResponse]:
    with connect_database() as connection:
        rows = connection.execute(
            """
            SELECT id, title, status, start_date, end_date
            FROM tasks ORDER BY id
            """
        ).fetchall()
    return [TaskResponse(**dict(row)) for row in rows]
