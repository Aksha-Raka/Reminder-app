"""Daftar, login, logout, dan restore sesi."""
from dataclasses import dataclass

from core.supabase_client import (clear_refresh_token, get_client, load_refresh_token, save_refresh_token)


class AuthError(Exception):
    """Error yang pesannya aman ditampilkan langsung ke user."""


@dataclass
class CurrentUser:
    id: str
    email: str
    display_name: str


def _to_user(user) -> CurrentUser:
    meta = user.user_metadata or {}
    email = user.email or ""
    return CurrentUser(
        id=user.id,
        email=email,
        display_name=meta.get("display_name") or email.split("@")[0],
    )


def sign_up(email: str, password: str, display_name: str) -> CurrentUser:
    client = get_client()
    try:
        res = client.auth.sign_up(
            {
                "email": email,
                "password": password,
                "options": {"data": {"display_name": display_name}},
            }
        )
    except Exception as e:  # noqa: BLE001
        raise AuthError(str(e)) from e

    if res.session is None:
        # Email confirmation di Supabase masih nyala
        raise AuthError("Akun dibuat. Cek email lu buat konfirmasi, lalu login.")
    save_refresh_token(res.session.refresh_token)
    return _to_user(res.user)


def sign_in(email: str, password: str) -> CurrentUser:
    client = get_client()
    try:
        res = client.auth.sign_in_with_password({"email": email, "password": password})
    except Exception as e:  # noqa: BLE001
        raise AuthError(str(e)) from e
    save_refresh_token(res.session.refresh_token)
    return _to_user(res.user)


def restore_session() -> CurrentUser | None:
    """Coba login otomatis pakai refresh token yang kesimpen. None kalau gagal."""
    token = load_refresh_token()
    if not token:
        return None
    try:
        res = get_client().auth.refresh_session(token)
        if res.session is None or res.user is None:
            raise ValueError("no session")
        save_refresh_token(res.session.refresh_token)
        return _to_user(res.user)
    except Exception:  # noqa: BLE001
        clear_refresh_token()
        return None


def sign_out() -> None:
    try:
        get_client().auth.sign_out()
    except Exception:  # noqa: BLE001
        pass
    clear_refresh_token()
