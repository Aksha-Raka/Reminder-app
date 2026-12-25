"""Bikin tim, gabung tim lewat kode undangan, dan list tim milik user."""
from dataclasses import dataclass

from core.supabase_client import get_client


class TeamError(Exception):
    """Error yang pesannya aman ditampilkan langsung ke user."""


@dataclass
class Team:
    id: str
    name: str
    invite_code: str


def _row_to_team(row) -> Team:
    if isinstance(row, list):  # PostgREST kadang ngebungkus hasil RPC dalam list
        row = row[0]
    return Team(id=row["id"], name=row["name"], invite_code=row["invite_code"])


def _clean_error(e: Exception) -> str:
    # Pesan dari `raise exception` di SQL ada di atribut message / args
    msg = getattr(e, "message", None) or str(e)
    return msg


def create_team(name: str) -> Team:
    try:
        res = get_client().rpc("create_team", {"team_name": name}).execute()
    except Exception as e:  # noqa: BLE001
        raise TeamError(_clean_error(e)) from e
    return _row_to_team(res.data)


def join_team(code: str) -> Team:
    try:
        res = get_client().rpc("join_team", {"code": code}).execute()
    except Exception as e:  # noqa: BLE001
        raise TeamError(_clean_error(e)) from e
    return _row_to_team(res.data)


def leave_team(team_id: str, user_id: str) -> None:
    """Keluar dari tim: hapus baris keanggotaan sendiri (diizinkan policy `members_leave`).

    Note yang pernah kamu kirim tetap ada di tim. Bisa gabung lagi pakai kode undangan.
    """
    client = get_client()
    try:
        client.table("team_members").delete().eq("team_id", team_id).eq("user_id", user_id).execute()
        # Verifikasi: kalau RLS menolak diam-diam, barisnya masih ada.
        still = (
            client.table("team_members")
            .select("user_id")
            .eq("team_id", team_id)
            .eq("user_id", user_id)
            .execute()
        )
    except Exception as e:  # noqa: BLE001
        raise TeamError(_clean_error(e)) from e
    if still.data:
        raise TeamError("Gagal keluar dari tim. Coba lagi atau cek policy members_leave di database.")


def my_teams() -> list[Team]:
    res = (
        get_client()
        .table("team_members")
        .select("teams(id, name, invite_code)")
        .execute()
    )
    return [_row_to_team(r["teams"]) for r in res.data if r.get("teams")]