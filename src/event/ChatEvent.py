from .CancellableEvent import CancellableEvent


class ChatEvent(CancellableEvent):
    def __init__(self, addr, username, message):
        super().__init__()
        self.addr = addr
        self.username = username
        self.message = message

    def get_message(self):
        return self.message

    def set_message(self, message):
        self.message = message