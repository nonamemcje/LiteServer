from .Event import Event


class CancellableEvent(Event):
    def __init__(self):
        super().__init__()
        self._cancelled = False

    def is_cancelled(self):
        return self._cancelled

    def set_cancelled(self, cancelled=True):
        self._cancelled = cancelled