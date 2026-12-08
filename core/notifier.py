"""System tray + notifikasi popup.

Karena ada tray icon, app tetap hidup di background walau window ditutup,
jadi notifikasi tetap bisa muncul. Listener realtime Supabase nanti ditambah di sini.
"""
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

ICON_PATH = Path(__file__).resolve().parent.parent / "assets" / "icon.png"


class Notifier(QObject):
    show_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(self, app: QApplication):
        super().__init__()
        icon = QIcon(str(ICON_PATH)) if ICON_PATH.exists() else app.style().standardIcon(
            QStyle.StandardPixmap.SP_MessageBoxInformation
        )
        self.tray = QSystemTrayIcon(icon, app)
        self.tray.setToolTip("Reminder App")

        menu = QMenu()
        open_action = QAction("Buka", menu)
        open_action.triggered.connect(self.show_requested.emit)
        quit_action = QAction("Keluar", menu)
        quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(open_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self._menu = menu  # jaga referensi biar ga di-garbage-collect

        self.tray.activated.connect(self._on_activated)
        self.tray.show()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_requested.emit()

    def notify(self, title: str, message: str, msecs: int = 5000) -> None:
        self.tray.showMessage(
            title, message, QSystemTrayIcon.MessageIcon.Information, msecs
        )
