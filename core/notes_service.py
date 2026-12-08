"""Note: kirim, lihat, tandai dibaca, hapus untuk saya, hapus untuk semua.

Catatan embed PostgREST: tabel `notes` punya relasi ke `profiles` lewat author_id DAN lewat
`note_recipients` (many-to-many), jadi harus pakai hint `profiles!author_id` biar tidak ambigu.
"""
from core.supabase_client import get_client
from models import Member, Note

NOTE_COLUMNS = (
    "id, team_id, author_id, title, body, kind, language, created_at, "
    "author:profiles!author_id(display_name), "
    "note_recipients(user_id, is_read, hidden), "
    "checklist_items(id, text, done, position)"
)


class NoteError(Exception):
    """Pesannya aman ditampilkan langsung ke user."""


def _msg(e: Exception) -> str:
    return getattr(e, "message", None) or str(e)


def list_members(team_id: str) -> list[Member]:
    res = (
        get_client()
        .table("team_members")
        .select("user_id, role, profiles(display_name)")
        .eq("team_id", team_id)
        .execute()
    )
    return [
        Member(r["user_id"], (r.get("profiles") or {}).get("display_name", "?"), r["role"])
        for r in res.data
    ]


def send_note(
    team_id: str,
    title: str,
    body: str,
    recipient_ids: list[str],
    kind: str = "text",
    language: str | None = None,
    checklist: list[str] | None = None,
) -> str:
    """Bikin note, lalu penerima dan item checklist-nya. Mengembalikan id note."""
    client = get_client()
    try:
        note = (
            client.table("notes")
            .insert(
                {
                    "team_id": team_id,
                    "title": title,
                    "body": body,
                    "kind": kind,
                    "language": language,
                }
            )
            .execute()
            .data[0]
        )
        if recipient_ids:
            client.table("note_recipients").insert(
                [{"note_id": note["id"], "user_id": uid} for uid in recipient_ids]
            ).execute()
        if checklist:
            client.table("checklist_items").insert(
                [
                    {"note_id": note["id"], "text": text, "position": i}
                    for i, text in enumerate(checklist)
                ]
            ).execute()
    except Exception as e:  # noqa: BLE001
        raise NoteError(_msg(e)) from e
    return note["id"]


def list_notes(team_id: str, me_id: str) -> list[Note]:
    """Semua note di tim ini yang boleh dilihat user (RLS), tanpa yang disembunyikan."""
    try:
        res = (
            get_client()
            .table("notes")
            .select(NOTE_COLUMNS)
            .eq("team_id", team_id)
            .order("created_at", desc=True)
            .execute()
        )
    except Exception as e:  # noqa: BLE001
        raise NoteError(_msg(e)) from e
    notes = [Note.from_row(r, me_id) for r in res.data]
    return [n for n in notes if not n.hidden]


def list_unread(me_id: str) -> list[dict]:
    """Note yang ditujukan ke user dan belum dibaca. Dipakai untuk polling notifikasi."""
    res = (
        get_client()
        .table("note_recipients")
        .select("note_id, is_read, notes(id, title, author:profiles!author_id(display_name))")
        .eq("user_id", me_id)
        .eq("is_read", False)
        .eq("hidden", False)
        .execute()
    )
    return res.data


def mark_read(note_id: str, me_id: str) -> None:
    (
        get_client()
        .table("note_recipients")
        .update({"is_read": True})
        .eq("note_id", note_id)
        .eq("user_id", me_id)
        .execute()
    )


def hide_note(note_id: str, me_id: str) -> None:
    """Hapus untuk saya: hanya disembunyikan di sisi penerima ini."""
    (
        get_client()
        .table("note_recipients")
        .update({"hidden": True})
        .eq("note_id", note_id)
        .eq("user_id", me_id)
        .execute()
    )


def delete_note(note_id: str) -> None:
    """Hapus untuk semua. Hanya berhasil kalau user adalah pembuat (dijaga RLS)."""
    try:
        get_client().table("notes").delete().eq("id", note_id).execute()
    except Exception as e:  # noqa: BLE001
        raise NoteError(_msg(e)) from e


def set_checklist_done(item_id: str, done: bool) -> None:
    get_client().table("checklist_items").update({"done": done}).eq("id", item_id).execute()
