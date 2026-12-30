class ConsoleSender:
    def __init__(self, server):
        self.server = server

    def send_message(self, message):
        print(f"\n[CONSOLE] {message}", flush=True)