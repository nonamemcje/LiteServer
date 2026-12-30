from .CancellableEvent import CancellableEvent


class BlockBreakEvent(CancellableEvent):
    def __init__(self, addr, position, block_id):
        super().__init__()
        self.addr = addr
        self.position = position
        self.block_id = block_id