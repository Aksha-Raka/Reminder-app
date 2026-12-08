"""Dataclass sederhana untuk data yang dipakai UI. Mengubah baris dari Supabase jadi objek."""
from dataclasses import dataclass, field
from datetime import datetime


def parse_dt(value: str | None) -> datetime | None:
    """ISO string dari Supabase -> datetime lokal (aware)."""
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()


def fmt_dt(dt: datetime | None) -> str:
    return dt.strftime("%d %b %Y %H:%M") if dt else ""


@dataclass
class Member:
    id: str
    name: str
    role: str = "member"


@dataclass
class ChecklistItem:
    id: str
    text: str
    done: bool = False
    position: int = 0


@dataclass
class Note:
    id: str
    team_id: str
    author_id: str
    author_name: str
    title: str
    body: str
    kind: str                      # 'text' atau 'code'
    language: str | None
    created_at: datetime | None
    is_read: bool = True           # untuk penulis note selalu True
    hidden: bool = False           # "hapus untuk saya"
    checklist: list[ChecklistItem] = field(default_factory=list)

    @classmethod
    def from_row(cls, row: dict, me_id: str) -> "Note":
        mine = [r for r in row.get("note_recipients") or [] if r["user_id"] == me_id]
        items = sorted(row.get("checklist_items") or [], key=lambda i: i["position"])
        author = row.get("author") or {}
        return cls(
            id=row["id"],
            team_id=row["team_id"],
            author_id=row["author_id"],
            author_name=author.get("display_name", "?"),
            title=row.get("title") or "",
            body=row.get("body") or "",
            kind=row.get("kind", "text"),
            language=row.get("language"),
            created_at=parse_dt(row.get("created_at")),
            is_read=mine[0]["is_read"] if mine else True,
            hidden=mine[0]["hidden"] if mine else False,
            checklist=[ChecklistItem(i["id"], i["text"], i["done"], i["position"]) for i in items],
        )


@dataclass
class Todo:
    id: str
    title: str
    status: str                    # 'open' | 'doing' | 'done'
    assignee_id: str | None
    assignee_name: str
    deadline: datetime | None
    created_by: str

    @classmethod
    def from_row(cls, row: dict) -> "Todo":
        assignee = row.get("assignee") or {}
        return cls(
            id=row["id"],
            title=row["title"],
            status=row["status"],
            assignee_id=row.get("assignee_id"),
            assignee_name=assignee.get("display_name", ""),
            deadline=parse_dt(row.get("deadline")),
            created_by=row["created_by"],
        )
