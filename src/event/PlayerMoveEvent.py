from .CancellableEvent import CancellableEvent


class PlayerMoveEvent(CancellableEvent):
    def __init__(self, addr, position, yaw, pitch):
        super().__init__()
        self.addr = addr
        self.position = position
        self.yaw = yaw
        self.pitch = pitch