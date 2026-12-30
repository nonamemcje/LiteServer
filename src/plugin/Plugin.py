from abc import ABC, abstractmethod


class Plugin(ABC):
    @abstractmethod
    def on_load(self):
        pass

    @abstractmethod
    def on_enable(self):
        pass

    @abstractmethod
    def on_disable(self):
        pass

    @abstractmethod
    def get_name(self):
        pass