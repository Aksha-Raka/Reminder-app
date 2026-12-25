"""Window utama: sidebar kiri, konten kanan. Ditutup = disembunyikan ke system tray."""
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core import notes_service, team_service
from core.worker import run_async
from ui.notes_view import NotesView
from ui.todo_view import TodoView


class MainWindow(QMainWindow):
    logout_requested = pyqtSignal()
    left_team = pyqtSignal()
    hidden_to_tray = pyqtSignal()

    def __init__(self, user, team):
        super().__init__()
        self.user, self.team = user, team
        self._really_close = False
        self.setWindowTitle(f"Reminder - {team.name}")
        self.resize(1000, 640)

        self.notes_view = NotesView(user, team)
        self.todo_view = TodoView(user, team)

        self.sidebar = QListWidget()
        self.sidebar.setFixedWidth(170)
        self.sidebar.addItems(["Notes", "Todo"])
        self.pages = QStackedWidget()
        self.pages.addWidget(self.notes_view)
        self.pages.addWidget(self.todo_view)
        self.sidebar.currentRowChanged.connect(self.pages.setCurrentIndex)

        # Header: info tim + kode undangan
        who = QLabel(f"{user.display_name}  ·  {team.name}")
        who.setStyleSheet("font-weight: 600;")
        code_btn = QPushButton(f"Kode undangan: {team.invite_code}  (salin)")
        code_btn.setFlat(True)
        code_btn.clicked.connect(lambda: QApplication.clipboard().setText(team.invite_code))
        leave_btn = QPushButton("Keluar tim")
        leave_btn.clicked.connect(self._confirm_leave)
        logout_btn = QPushButton("Keluar akun")
        logout_btn.clicked.connect(self.logout_requested.emit)
        header = QHBoxLayout()
        header.setContentsMargins(8, 6, 8, 6)
        header.addWidget(who)
        header.addStretch()
        header.addWidget(code_btn)
        header.addWidget(leave_btn)
        header.addWidget(logout_btn)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.addWidget(self.sidebar)
        body.addWidget(self.pages, 1)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(header)
        layout.addLayout(body, 1)
        self.setCentralWidget(root)

        self.sidebar.setCurrentRow(0)
        self.reload_all()

    def reload_all(self) -> None:
        run_async(notes_service.list_members, self._members_loaded, None, self.team.id)
        self.notes_view.refresh()
        self.todo_view.refresh()

    def _members_loaded(self, members) -> None:
        self.notes_view.set_members(members)
        self.todo_view.set_members(members)

    def _confirm_leave(self) -> None:
        answer = QMessageBox.question(
            self,
            "Keluar tim",
            f"Keluar dari tim \"{self.team.name}\"?\n\n"
            "Kamu ga bakal bisa lihat note dan todo tim ini lagi. "
            "Bisa gabung lagi nanti pakai kode undangan.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        run_async(
            team_service.leave_team,
            lambda _r: self.left_team.emit(),
            lambda msg: QMessageBox.warning(self, "Gagal keluar tim", msg),
            self.team.id,
            self.user.id,
        )

    def force_close(self) -> None:
        """Tutup beneran (dipakai saat logout atau quit), bukan sembunyi ke tray."""
        self._really_close = True
        self.close()

    def closeEvent(self, event) -> None:
        if self._really_close:
            event.accept()
            return
        event.ignore()
        self.hide()
        self.hidden_to_tray.emit()