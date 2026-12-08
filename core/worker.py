"""Jalankan fungsi lambat (panggilan jaringan) di thread lain supaya UI tidak freeze.

Pakai:
    run_async(notes_service.list_notes, self.render, self.show_error, team_id, me_id)

`on_done` dan `on_error` dipanggil di thread UI, jadi aman menyentuh widget di dalamnya.
"""
from PyQt6.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal

_active: set = set()   # jaga referensi supaya worker tidak di-garbage-collect saat jalan


class _Signals(QObject):
    done = pyqtSignal(object)
    failed = pyqtSignal(str)


class _Worker(QRunnable):
    def __init__(self, fn, args, kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs
        self.signals = _Signals()

    def run(self):
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as e:  # noqa: BLE001
            self.signals.failed.emit(str(e))
        else:
            self.signals.done.emit(result)


def run_async(fn, on_done=None, on_error=None, *args, **kwargs):
    w = _Worker(fn, args, kwargs)
    _active.add(w)

    def _finish(_=None):
        _active.discard(w)

    if on_done:
        w.signals.done.connect(on_done)
    if on_error:
        w.signals.failed.connect(on_error)
    w.signals.done.connect(_finish)
    w.signals.failed.connect(_finish)
    QThreadPool.globalInstance().start(w)
