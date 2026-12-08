"""Todo tim: tambah, daftar, ubah status, hapus.

`todos` punya dua FK ke `profiles` (assignee_id dan created_by), jadi embed harus pakai hint.
"""
from datetime import datetime

from core.supabase_client import get_client
from models import Todo

STATUS_FLOW = {"open": "doing", "doing": "done", "done": "open"}


class TodoError(Exception):
    """Pesannya aman ditampilkan langsung ke user."""


def _msg(e: Exception) -> str:
    return getattr(e, "message", None) or str(e)


def list_todos(team_id: str) -> list[Todo]:
    try:
        res = (
            get_client()
            .table("todos")
            .select(
                "id, title, status, assignee_id, deadline, created_by, "
                "assignee:profiles!assignee_id(display_name)"
            )
            .eq("team_id", team_id)
            .order("created_at", desc=True)
            .execute()
        )
    except Exception as e:  # noqa: BLE001
        raise TodoError(_msg(e)) from e
    return [Todo.from_row(r) for r in res.data]


def add_todo(
    team_id: str,
    title: str,
    assignee_id: str | None = None,
    deadline: datetime | None = None,
) -> None:
    try:
        get_client().table("todos").insert(
            {
                "team_id": team_id,
                "title": title,
                "assignee_id": assignee_id,
                "deadline": deadline.isoformat() if deadline else None,
            }
        ).execute()
    except Exception as e:  # noqa: BLE001
        raise TodoError(_msg(e)) from e


def set_status(todo_id: str, status: str) -> None:
    try:
        get_client().table("todos").update({"status": status}).eq("id", todo_id).execute()
    except Exception as e:  # noqa: BLE001
        raise TodoError(_msg(e)) from e


def delete_todo(todo_id: str) -> None:
    """Hanya pembuat todo yang bisa menghapus (dijaga RLS)."""
    try:
        get_client().table("todos").delete().eq("id", todo_id).execute()
    except Exception as e:  # noqa: BLE001
        raise TodoError(_msg(e)) from e
