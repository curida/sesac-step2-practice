"""SQLite에 할 일을 저장하고 조회하는 도구."""

from datetime import date
from pathlib import Path
import sqlite3

from langchain_core.tools import tool
from pydantic import BaseModel, Field


DB_PATH = Path(__file__).with_name("todos.db")
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY,
    content TEXT NOT NULL,
    due_date TEXT NOT NULL
)
"""


class AddTodoInput(BaseModel):
    """할 일 등록 인자."""

    content: str = Field(description="등록할 할 일 내용")
    due_date: str = Field(description="할 일 날짜 (YYYY-MM-DD)")


class GetTodosInput(BaseModel):
    """할 일 조회 인자."""

    due_date: str | None = Field(
        default=None,
        description="YYYY-MM-DD 날짜. 생략하면 모든 할 일을 조회한다.",
    )


def _valid_date(value: str) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _create_table(connection: sqlite3.Connection) -> None:
    connection.execute(CREATE_TABLE_SQL)


@tool(args_schema=AddTodoInput)
def add_todo(content: str, due_date: str) -> str:
    """할 일 내용과 날짜(YYYY-MM-DD)를 저장한다."""
    if not content.strip():
        return "할 일 내용을 입력해 주세요."
    if not _valid_date(due_date):
        return "실제 달력에 있는 날짜를 YYYY-MM-DD 형식으로 입력해 주세요."

    connection = None
    try:
        connection = sqlite3.connect(DB_PATH)
        _create_table(connection)
        connection.execute(
            "INSERT INTO todos (content, due_date) VALUES (?, ?)",
            (content.strip(), due_date),
        )
        connection.commit()
        return f"할 일을 등록했습니다: {content.strip()} ({due_date})"
    except sqlite3.Error:
        return "할 일을 저장하지 못했습니다. 데이터베이스 파일을 확인해 주세요."
    finally:
        if connection is not None:
            connection.close()


@tool(args_schema=GetTodosInput)
def get_todos(due_date: str | None = None) -> str:
    """날짜를 지정하면 그날 할 일을, 생략하면 전체 할 일을 조회한다."""
    if due_date is not None and not _valid_date(due_date):
        return "실제 달력에 있는 날짜를 YYYY-MM-DD 형식으로 입력해 주세요."

    connection = None
    try:
        connection = sqlite3.connect(DB_PATH)
        _create_table(connection)
        if due_date is None:
            rows = connection.execute(
                "SELECT due_date, content FROM todos ORDER BY due_date, id"
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT due_date, content FROM todos WHERE due_date = ? ORDER BY id",
                (due_date,),
            ).fetchall()
    except sqlite3.Error:
        return "할 일을 조회하지 못했습니다. 데이터베이스 파일을 확인해 주세요."
    finally:
        if connection is not None:
            connection.close()

    if not rows:
        if due_date is None:
            return "등록된 할 일이 없습니다."
        return f"{due_date}에는 할 일이 없습니다."

    title = "등록된 할 일" if due_date is None else f"{due_date}의 할 일"
    lines = [f"- {row_date} {content}" for row_date, content in rows]
    return f"{title}:\n" + "\n".join(lines)
