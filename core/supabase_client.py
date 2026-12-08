"""Koneksi ke Supabase + penyimpanan sesi login lokal."""
import os
from pathlib import Path

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

APP_DIR = Path.home() / ".reminder_app"
SESSION_FILE = APP_DIR / "session"

_client: Client | None = None


def get_client() -> Client:
    """Satu client dipakai bareng di seluruh app (singleton)."""
    global _client
    if _client is None:
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_ANON_KEY")
        if not url or not key:
            raise RuntimeError(
                "SUPABASE_URL / SUPABASE_ANON_KEY belum diisi. "
                "Copy .env.example jadi .env lalu isi dari Supabase Dashboard."
            )
        _client = create_client(url, key)
    return _client


# --- Simpan refresh token biar ga perlu login ulang tiap buka app -------------
# Catatan: ini plain file. Nanti bisa diganti pakai library `keyring` biar lebih aman.

def save_refresh_token(token: str) -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    SESSION_FILE.write_text(token, encoding="utf-8")
    try:
        SESSION_FILE.chmod(0o600)
    except OSError:
        pass


def load_refresh_token() -> str | None:
    try:
        token = SESSION_FILE.read_text(encoding="utf-8").strip()
        return token or None
    except OSError:
        return None


def clear_refresh_token() -> None:
    try:
        SESSION_FILE.unlink()
    except OSError:
        pass
