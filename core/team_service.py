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


def my_teams() -> list[Team]:
    res = (
        get_client()
        .table("team_members")
        .select("teams(id, name, invite_code)")
        .execute()
    )
    return [_row_to_team(r["teams"]) for r in res.data if r.get("teams")]
