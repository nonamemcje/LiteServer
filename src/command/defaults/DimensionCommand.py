from ..Command import Command

class DimensionCommand(Command):
    def __init__(self, server):
        super().__init__("dimension", "Переключить измерение (0=Overworld, 1=Nether, 2=End)")
        self.server = server

    def execute(self, sender, args):
        if not args:
            sender.send_message("Usage: /dimension <0|1|2>")
            return
        try:
            dim = int(args[0])
        except ValueError:
            sender.send_message("Invalid dimension")
            return
        if dim not in (0, 1, 2):
            sender.send_message("Dimension must be 0, 1 or 2")
            return
        # Пока просто сообщение; полноценный телепорт добавим позже
        sender.send_message(f"Switching to dimension {dim} (not implemented yet)")