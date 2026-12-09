# Task Manager API

A FastAPI service for creating, listing, updating, and deleting tasks. Tasks are
stored in a local SQLite database.

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

By default, the database is `tasks.db` beside `main.py`. Set
`TASK_DATABASE_PATH` to use a different SQLite file.

Open `http://127.0.0.1:8000` in your browser to use the task manager. You can
add tasks, start or complete them, filter your list, and reopen completed tasks.
Set optional planned start and end dates when adding a task. The end date cannot
be before the start date. Only tasks that have not been started can be removed.

Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

## Endpoints

- `POST /create-task` — create a task with `{"title": "Need to go for shopping"}`.
  New tasks always start as `PENDING`; optional `start_date` and `end_date`
  fields use `YYYY-MM-DD` dates.
- `PATCH /modify-status/{task_id}` — update status with
  `{"status": "ONGOING"}`. Allowed statuses are `PENDING`, `ONGOING`, and
  `COMPLETED`.
- `DELETE /delete-task/{task_id}` — delete a task only when it is `PENDING`.
  Returns `409 Conflict` for ongoing or completed tasks.
- `GET /list-tasks` — list all tasks in creation order.

Unknown task IDs return `404 Not Found`.
Existing SQLite databases are upgraded with empty date fields automatically.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```
