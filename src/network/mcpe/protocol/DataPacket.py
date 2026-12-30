class DataPacket:
    NETWORK_ID = -1

    def __init__(self):
        self._raw = b""

    def pid(self):
        return self.NETWORK_ID

    def encode(self):
        raise NotImplementedError

    def decode(self):
        raise NotImplementedError