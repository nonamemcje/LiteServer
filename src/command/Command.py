class Command:
    def __init__(self, name, description="", usage=""):
        self.name = name
        self.description = description
        self.usage = usage

    def execute(self, sender, args):
        raise NotImplementedError