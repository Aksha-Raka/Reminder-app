"""Halaman Todo tim."""
from PyQt6.QtCore import QDateTime, Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import todo_service
from core.worker import run_async
from models import fmt_dt

STATUS_LABEL = {"open": "[ ]", "doing": "[~]", "done": "[x]"}


class TodoView(QWidget):
    def __init__(self, user, team):
        super().__init__()
        self.user, self.team = user, team
        self.members = []

        self.title = QLineEdit()
        self.title.setPlaceholderText("Todo baru...")
        self.title.returnPressed.connect(self.add)
        self.assignee = QComboBox()
        self.assignee.addItem("Siapa saja", None)
        self.use_deadline = QCheckBox("Deadline")
        self.deadline = QDateTimeEdit(QDateTime.currentDateTime().addDays(1))
        self.deadline.setCalendarPopup(True)
        self.deadline.setDisplayFormat("dd MMM yyyy HH:mm")
        self.deadline.setEnabled(False)
        self.use_deadline.toggled.connect(self.deadline.setEnabled)
        add_btn = QPushButton("Tambah")
        add_btn.clicked.connect(self.add)

        form = QHBoxLayout()
        form.addWidget(self.title, 1)
        form.addWidget(self.assignee)
        form.addWidget(self.use_deadline)
        form.addWidget(self.deadline)
        form.addWidget(add_btn)

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self.advance)

        next_btn = QPushButton("Ganti status")
        next_btn.clicked.connect(lambda: self.advance(self.list.currentItem()))
        del_btn = QPushButton("Hapus")
        del_btn.clicked.connect(self.delete_selected)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)
        actions = QHBoxLayout()
        actions.addWidget(QLabel("Klik dua kali untuk ganti status: open, doing, done"))
        actions.addStretch()
        actions.addWidget(next_btn)
        actions.addWidget(del_btn)
        actions.addWidget(refresh_btn)

        self.status = QLabel("")
        self.status.setStyleSheet("color: #c0392b;")

        root = QVBoxLayout(self)
        root.addLayout(form)
        root.addWidget(self.list, 1)
        root.addLayout(actions)
        root.addWidget(self.status)

    def set_members(self, members) -> None:
        self.members = members
        self.assignee.clear()
        self.assignee.addItem("Siapa saja", None)
        for m in members:
            self.assignee.addItem(m.name, m.id)

    def refresh(self) -> None:
        run_async(todo_service.list_todos, self._loaded, self._error, self.team.id)

    def _loaded(self, todos) -> None:
        self.status.setText("")
        self.list.clear()
        for t in todos:
            parts = [f"{STATUS_LABEL.get(t.status, '[ ]')} {t.title}"]
            if t.assignee_name:
                parts.append(f"@{t.assignee_name}")
            if t.deadline:
                parts.append(f"deadline {fmt_dt(t.deadline)}")
            item = QListWidgetItem("  ·  ".join(parts))
            item.setData(Qt.ItemDataRole.UserRole, t)
            if t.status == "done":
                f = item.font()
                f.setStrikeOut(True)
                item.setFont(f)
            self.list.addItem(item)

    def _error(self, message: str) -> None:
        self.status.setText(message)

    def add(self) -> None:
        title = self.title.text().strip()
        if not title:
            return
        deadline = (
            self.deadline.dateTime().toPyDateTime().astimezone()
            if self.use_deadline.isChecked()
            else None
        )
        assignee_id = self.assignee.currentData()
        self.title.clear()
        run_async(
            todo_service.add_todo,
            lambda _r: self.refresh(),
            self._error,
            self.team.id,
            title,
            assignee_id,
            deadline,
        )

    def advance(self, item) -> None:
        if not item:
            return
        todo = item.data(Qt.ItemDataRole.UserRole)
        new_status = todo_service.STATUS_FLOW[todo.status]
        run_async(todo_service.set_status, lambda _r: self.refresh(), self._error, todo.id, new_status)

    def delete_selected(self) -> None:
        item = self.list.currentItem()
        if not item:
            return
        todo = item.data(Qt.ItemDataRole.UserRole)
        run_async(todo_service.delete_todo, lambda _r: self.refresh(), self._error, todo.id)
