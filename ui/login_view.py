"""Layar login dan daftar."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import auth_service
from core.worker import run_async


class LoginView(QWidget):
    logged_in = pyqtSignal(object)   # CurrentUser
    closed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Reminder - Masuk")
        self.setFixedWidth(360)
        self._signup_mode = False

        title = QLabel("Reminder")
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.name = QLineEdit()
        self.name.setPlaceholderText("Nama tampilan")
        self.email = QLineEdit()
        self.email.setPlaceholderText("email@contoh.com")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Password (min. 6 karakter)")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.returnPressed.connect(self.submit)

        self.form = QFormLayout()
        self.name_label = QLabel("Nama")
        self.form.addRow(self.name_label, self.name)
        self.form.addRow("Email", self.email)
        self.form.addRow("Password", self.password)

        self.error = QLabel("")
        self.error.setStyleSheet("color: #c0392b;")
        self.error.setWordWrap(True)

        self.submit_btn = QPushButton("Masuk")
        self.submit_btn.clicked.connect(self.submit)
        self.toggle_btn = QPushButton("Belum punya akun? Daftar")
        self.toggle_btn.setFlat(True)
        self.toggle_btn.clicked.connect(self.toggle_mode)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)
        layout.addWidget(title)
        layout.addLayout(self.form)
        layout.addWidget(self.error)
        layout.addWidget(self.submit_btn)
        layout.addWidget(self.toggle_btn)

        self._apply_mode()

    def _apply_mode(self) -> None:
        self.name.setVisible(self._signup_mode)
        self.name_label.setVisible(self._signup_mode)
        self.submit_btn.setText("Daftar" if self._signup_mode else "Masuk")
        self.toggle_btn.setText(
            "Sudah punya akun? Masuk" if self._signup_mode else "Belum punya akun? Daftar"
        )
        self.error.setText("")

    def toggle_mode(self) -> None:
        self._signup_mode = not self._signup_mode
        self._apply_mode()

    def submit(self) -> None:
        email = self.email.text().strip()
        password = self.password.text()
        name = self.name.text().strip()
        if not email or not password:
            self.error.setText("Email dan password wajib diisi.")
            return
        if self._signup_mode and not name:
            self.error.setText("Nama tampilan wajib diisi.")
            return

        self.submit_btn.setEnabled(False)
        self.error.setText("")
        if self._signup_mode:
            run_async(auth_service.sign_up, self._ok, self._fail, email, password, name)
        else:
            run_async(auth_service.sign_in, self._ok, self._fail, email, password)

    def _ok(self, user) -> None:
        self.submit_btn.setEnabled(True)
        self.logged_in.emit(user)

    def _fail(self, message: str) -> None:
        self.submit_btn.setEnabled(True)
        self.error.setText(message)

    def closeEvent(self, event) -> None:
        self.closed.emit()
        super().closeEvent(event)
