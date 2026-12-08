"""Dialog buat tim baru atau gabung pakai kode undangan."""
from PyQt6.QtWidgets import (
    QDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core import team_service


class TeamDialog(QDialog):
    """Setelah exec() == Accepted, hasilnya ada di `self.team`."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tim")
        self.setMinimumWidth(380)
        self.team = None

        self.create_name = QLineEdit()
        self.create_name.setPlaceholderText("Nama tim, misal: Tim Alpha")
        create_btn = QPushButton("Buat tim")
        create_btn.clicked.connect(self._create)

        self.join_code = QLineEdit()
        self.join_code.setPlaceholderText("Kode undangan (8 karakter)")
        join_btn = QPushButton("Gabung")
        join_btn.clicked.connect(self._join)

        tabs = QTabWidget()
        tabs.addTab(self._page(self.create_name, create_btn), "Buat tim")
        tabs.addTab(self._page(self.join_code, join_btn), "Gabung tim")

        self.error = QLabel("")
        self.error.setStyleSheet("color: #c0392b;")
        self.error.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Kamu belum punya tim. Buat baru atau gabung ke tim temen."))
        layout.addWidget(tabs)
        layout.addWidget(self.error)

    @staticmethod
    def _page(field: QLineEdit, button: QPushButton) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(field)
        lay.addWidget(button)
        lay.addStretch()
        return page

    # Dipanggil langsung (blocking) karena cuma sekali, dan user memang menunggu.
    def _create(self) -> None:
        self._run(lambda: team_service.create_team(self.create_name.text()))

    def _join(self) -> None:
        self._run(lambda: team_service.join_team(self.join_code.text()))

    def _run(self, action) -> None:
        try:
            self.team = action()
        except team_service.TeamError as e:
            self.error.setText(str(e))
            return
        self.accept()
