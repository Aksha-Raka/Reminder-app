from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core import notes_service
from core.worker import run_async
from models import fmt_dt

LANGUAGES = ["python", "javascript", "typescript", "sql", "bash", "json", "html", "css", "other"]


def mono_font() -> QFont:
    f = QFont("Consolas")
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setPointSize(10)
    return f


class NoteComposeDialog(QDialog):
    """Form kirim note baru. Hasil ada di `self.result_data` setelah Accepted."""

    def __init__(self, members, me_id: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Note baru")
        self.resize(560, 640)
        self.result_data = None

        self.title = QLineEdit()
        self.kind = QComboBox()
        self.kind.addItem("Teks biasa", "text")
        self.kind.addItem("Code", "code")
        self.kind.currentIndexChanged.connect(self._kind_changed)
        self.language = QComboBox()
        self.language.addItems(LANGUAGES)
        self.language.setEnabled(False)

        self.body = QPlainTextEdit()
        self.body.setPlaceholderText("Tulis note di sini...")
        self.checklist = QPlainTextEdit()
        self.checklist.setPlaceholderText("Checklist (opsional), satu item per baris")
        self.checklist.setMaximumHeight(90)

        self.member_boxes: list[tuple[QCheckBox, str]] = []
        members_box = QVBoxLayout()
        select_all = QCheckBox("Pilih semua")
        select_all.toggled.connect(lambda on: [cb.setChecked(on) for cb, _ in self.member_boxes])
        members_box.addWidget(select_all)
        for m in members:
            if m.id == me_id:
                continue
            cb = QCheckBox(m.name)
            self.member_boxes.append((cb, m.id))
            members_box.addWidget(cb)
        if not self.member_boxes:
            members_box.addWidget(QLabel("Belum ada anggota lain. Bagikan kode undangan dulu."))

        form = QFormLayout()
        form.addRow("Judul", self.title)
        form.addRow("Jenis", self.kind)
        form.addRow("Bahasa", self.language)

        self.error = QLabel("")
        self.error.setStyleSheet("color: #c0392b;")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Kirim")
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.body, 1)
        layout.addWidget(self.checklist)
        layout.addWidget(QLabel("Kirim ke:"))
        layout.addLayout(members_box)
        layout.addWidget(self.error)
        layout.addWidget(buttons)

    def _kind_changed(self) -> None:
        is_code = self.kind.currentData() == "code"
        self.language.setEnabled(is_code)
        self.body.setFont(mono_font() if is_code else QApplication.font())

    def _accept(self) -> None:
        recipients = [uid for cb, uid in self.member_boxes if cb.isChecked()]
        body = self.body.toPlainText()
        if not body.strip() and not self.title.text().strip():
            self.error.setText("Judul atau isi note harus diisi.")
            return
        if not recipients:
            self.error.setText("Pilih minimal satu penerima.")
            return
        is_code = self.kind.currentData() == "code"
        items = [ln.strip() for ln in self.checklist.toPlainText().splitlines() if ln.strip()]
        self.result_data = {
            "title": self.title.text().strip(),
            "body": body,
            "recipient_ids": recipients,
            "kind": self.kind.currentData(),
            "language": self.language.currentText() if is_code else None,
            "checklist": items,
        }
        self.accept()


class NotesView(QWidget):
    def __init__(self, user, team):
        super().__init__()
        self.user, self.team = user, team
        self.members = []
        self.notes = []
        self._current = None
        self._loading_checks = False

        new_btn = QPushButton("Note baru")
        new_btn.clicked.connect(self.compose)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Cari note...")
        self.search.textChanged.connect(self._render_list)

        top = QHBoxLayout()
        top.addWidget(new_btn)
        top.addWidget(self.search, 1)
        top.addWidget(refresh_btn)

        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._selected)

        self.header = QLabel("Pilih note di kiri")
        self.header.setStyleSheet("font-size: 16px; font-weight: 600;")
        self.header.setWordWrap(True)
        self.meta = QLabel("")
        self.meta.setStyleSheet("color: gray;")
        self.body = QPlainTextEdit()
        self.body.setReadOnly(True)
        self.checklist = QListWidget()
        self.checklist.setMaximumHeight(130)
        self.checklist.itemChanged.connect(self._check_toggled)
        self.checklist.hide()

        self.copy_btn = QPushButton("Salin isi")
        self.copy_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(self.body.toPlainText())
        )
        self.delete_btn = QPushButton("Hapus")
        self.delete_btn.clicked.connect(self.delete_current)
        actions = QHBoxLayout()
        actions.addWidget(self.copy_btn)
        actions.addStretch()
        actions.addWidget(self.delete_btn)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(8, 0, 0, 0)
        rl.addWidget(self.header)
        rl.addWidget(self.meta)
        rl.addWidget(self.body, 1)
        rl.addWidget(self.checklist)
        rl.addLayout(actions)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 8, 0)
        ll.addLayout(top)
        ll.addWidget(self.list, 1)

        split = QSplitter()
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        split.setSizes([320, 560])

        self.status = QLabel("")
        self.status.setStyleSheet("color: #c0392b;")

        root = QVBoxLayout(self)
        root.addWidget(split, 1)
        root.addWidget(self.status)
        self._show_note(None)

    # --- data ---------------------------------------------------------------
    def set_members(self, members) -> None:
        self.members = members

    def refresh(self) -> None:
        run_async(notes_service.list_notes, self._loaded, self._error, self.team.id, self.user.id)

    def _loaded(self, notes) -> None:
        self.status.setText("")
        self.notes = notes
        self._render_list()

    def _error(self, message: str) -> None:
        self.status.setText(message)

    def _render_list(self) -> None:
        query = self.search.text().strip().lower()
        keep_id = self._current.id if self._current else None
        self.list.blockSignals(True)
        self.list.clear()
        select_row = -1
        for n in self.notes:
            if query and query not in (n.title + " " + n.body).lower():
                continue
            first_line = n.body.strip().splitlines()[0][:40] if n.body.strip() else ""
            label = n.title or first_line or "(kosong)"
            unread = not n.is_read
            text = f"{'● ' if unread else ''}{label}\n{n.author_name} · {fmt_dt(n.created_at)}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, n)
            if unread:
                f = item.font()
                f.setBold(True)
                item.setFont(f)
            self.list.addItem(item)
            if n.id == keep_id:
                select_row = self.list.count() - 1
        self.list.blockSignals(False)
        if select_row >= 0:
            self.list.setCurrentRow(select_row)
        elif self._current:
            self._show_note(None)

    def _selected(self, item, _prev=None) -> None:
        note = item.data(Qt.ItemDataRole.UserRole) if item else None
        self._show_note(note)
        if note and not note.is_read and note.author_id != self.user.id:
            note.is_read = True
            run_async(notes_service.mark_read, None, None, note.id, self.user.id)
            f = item.font()
            f.setBold(False)
            item.setFont(f)
            item.setText(item.text().replace("● ", "", 1))

    def _show_note(self, note) -> None:
        self._current = note
        has = note is not None
        self.copy_btn.setEnabled(has)
        self.delete_btn.setEnabled(has)
        if not has:
            self.header.setText("Pilih note di kiri")
            self.meta.setText("")
            self.body.setPlainText("")
            self.checklist.hide()
            return
        self.header.setText(note.title or "(tanpa judul)")
        kind = f"code ({note.language})" if note.kind == "code" else "teks"
        self.meta.setText(f"{note.author_name} · {fmt_dt(note.created_at)} · {kind}")
        self.body.setFont(mono_font() if note.kind == "code" else QApplication.font())
        # TODO: syntax highlight pakai pygments untuk note.kind == "code"
        self.body.setPlainText(note.body)
        self.delete_btn.setText("Hapus untuk semua" if note.author_id == self.user.id else "Hapus untuk saya")

        self._loading_checks = True
        self.checklist.clear()
        for ci in note.checklist:
            it = QListWidgetItem(ci.text)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if ci.done else Qt.CheckState.Unchecked)
            it.setData(Qt.ItemDataRole.UserRole, ci)
            self.checklist.addItem(it)
        self.checklist.setVisible(bool(note.checklist))
        self._loading_checks = False

    # --- aksi ---------------------------------------------------------------
    def _check_toggled(self, item) -> None:
        if self._loading_checks:
            return
        ci = item.data(Qt.ItemDataRole.UserRole)
        ci.done = item.checkState() == Qt.CheckState.Checked
        run_async(notes_service.set_checklist_done, None, self._error, ci.id, ci.done)

    def compose(self) -> None:
        dlg = NoteComposeDialog(self.members, self.user.id, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        data = dlg.result_data
        run_async(
            lambda: notes_service.send_note(self.team.id, **data),
            lambda _id: self.refresh(),
            self._error,
        )

    def delete_current(self) -> None:
        note = self._current
        if not note:
            return
        mine = note.author_id == self.user.id
        text = (
            "Hapus note ini untuk SEMUA orang? Tidak bisa dibatalkan."
            if mine
            else "Sembunyikan note ini dari daftar kamu? Di orang lain tetap ada."
        )
        if QMessageBox.question(self, "Hapus note", text) != QMessageBox.StandardButton.Yes:
            return
        fn = (
            (lambda: notes_service.delete_note(note.id))
            if mine
            else (lambda: notes_service.hide_note(note.id, self.user.id))
        )
        run_async(fn, lambda _r: self.refresh(), self._error)
