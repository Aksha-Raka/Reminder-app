"""Entry point. Jalankan dari root repo:  python main.py"""
import sys

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from core import auth_service, notes_service, team_service
from core.notifier import Notifier
from core.supabase_client import get_client
from core.worker import run_async
from ui.login_view import LoginView
from ui.main_window import MainWindow
from ui.team_dialog import TeamDialog

POLL_INTERVAL_MS = 30_000


class AppController:
    def __init__(self, app: QApplication):
        self.app = app
        self.user = None
        self.team = None
        self.login: LoginView | None = None
        self.window: MainWindow | None = None
        self._seen: set[str] = set()      # note_id yang sudah pernah dinotifikasi
        self._seeded = False              # polling pertama cuma mengisi _seen, tanpa toast

        self.notifier = Notifier(app)
        self.notifier.show_requested.connect(self.show_window)
        self.notifier.quit_requested.connect(self.quit)

        self.timer = QTimer()
        self.timer.timeout.connect(self.poll)

    # --- alur app -------------------------------------------------------------
    def start(self) -> None:
        user = auth_service.restore_session()   # TODO: pindahkan ke run_async kalau terasa lambat
        if user:
            self.on_logged_in(user)
        else:
            self.show_login()

    def show_login(self) -> None:
        self.login = LoginView()
        self.login.logged_in.connect(self.on_logged_in)
        self.login.closed.connect(self.quit)   # tutup login tanpa masuk = keluar app
        self.login.show()

    def on_logged_in(self, user) -> None:
        self.user = user
        if self.login:
            self.login.closed.disconnect(self.quit)
            self.login.close()
            self.login = None

        self.pick_team_and_open()

    def pick_team_and_open(self) -> None:
        """Pilih tim pertama user; kalau belum punya tim, tampilkan dialog buat/gabung."""
        try:
            teams = team_service.my_teams()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(None, "Gagal memuat tim", str(e))
            self.logout()
            return

        if not teams:
            dlg = TeamDialog()
            if dlg.exec() != QDialog.DialogCode.Accepted:
                self.logout()
                return
            self.team = dlg.team
        else:
            self.team = teams[0]   # TODO: kalau user ada di banyak tim, kasih pilihan

        self.open_window()

    def on_left_team(self) -> None:
        """Dipanggil setelah user keluar dari tim: tutup window lama, lalu pilih tim lain."""
        self.timer.stop()
        if self.window:
            self.window.force_close()
            self.window = None
        self.team = None
        self.pick_team_and_open()

    def open_window(self) -> None:
        self.window = MainWindow(self.user, self.team)
        self.window.logout_requested.connect(self.logout)
        self.window.left_team.connect(self.on_left_team)
        self.window.hidden_to_tray.connect(self._tray_hint)
        self.window.show()
        self._seen.clear()
        self._seeded = False
        self.poll()
        self.timer.start(POLL_INTERVAL_MS)

    def show_window(self) -> None:
        if self.window:
            self.window.show()
            self.window.raise_()
            self.window.activateWindow()

    def logout(self) -> None:
        self.timer.stop()
        auth_service.sign_out()
        self.user = self.team = None
        if self.window:
            self.window.force_close()
            self.window = None
        self.show_login()

    def quit(self) -> None:
        self.timer.stop()
        if self.window:
            self.window.force_close()
        self.notifier.tray.hide()
        self.app.quit()

    def _tray_hint(self) -> None:
        self.notifier.notify("Reminder masih jalan", "Klik ikon tray untuk membuka lagi.", 3000)

    # --- notifikasi (polling) -------------------------------------------------
    def poll(self) -> None:
        if not self.user:
            return
        run_async(notes_service.list_unread, self._on_unread, None, self.user.id)

    def _on_unread(self, rows) -> None:
        new_rows = [r for r in rows if r["note_id"] not in self._seen]
        self._seen.update(r["note_id"] for r in rows)
        if not self._seeded:
            self._seeded = True
            return
        if not new_rows:
            return
        for r in new_rows:
            note = r.get("notes") or {}
            author = (note.get("author") or {}).get("display_name", "Seseorang")
            self.notifier.notify(f"Note baru dari {author}", note.get("title") or "(tanpa judul)")
        if self.window:
            self.window.notes_view.refresh()


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)   # app tetap hidup di tray saat window ditutup

    try:
        get_client()
    except RuntimeError as e:
        QMessageBox.critical(None, "Konfigurasi belum lengkap", str(e))
        return 1

    controller = AppController(app)
    controller.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())