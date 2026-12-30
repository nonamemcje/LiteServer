from .Event import Event


class PlayerQuitEvent(Event):
    def __init__(self, addr, username):
        super().__init__()
        self.addr = addr
        self.username = username