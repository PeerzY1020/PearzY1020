import threading

from PySide6.QtCore import QThread, Signal

from .engine import run


class Job(QThread):
    update = Signal(str, object)
    saved = Signal(object)
    failed = Signal(str)

    def __init__(self, store, items, bulk=False):
        super().__init__()
        self.store = store
        self.items = items
        self.bulk = bulk
        self.halt = threading.Event()

    def notify(self, kind, v):
        if self.bulk:
            return
        self.update.emit(kind, v)
        if kind in ("trace", "liv"):
            self.halt.wait(0.026 if kind == "trace" else 0.042)

    def run(self):
        try:
            for j, (sn, lot, product, p, mode) in enumerate(self.items):
                if self.bulk:
                    if self.halt.is_set():
                        break
                    self.update.emit("batch", (j + 1, len(self.items), lot))
                r = run(
                    sn,
                    lot,
                    product,
                    p,
                    mode,
                    self.notify,
                    self.halt.is_set,
                    self.store.attempt(product, sn),
                )
                self.store.insert(r)
                if not self.bulk or self.halt.is_set() or j == len(self.items) - 1:
                    self.saved.emit(r)
                if self.halt.is_set():
                    break
        except Exception as e:
            self.failed.emit(str(e))
