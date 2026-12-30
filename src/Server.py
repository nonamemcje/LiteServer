import time
import threading
import os
import sys
from .CoreConstants import TARGET_SECONDS_PER_TICK
from .utils.Logger import get_logger
from .utils.LoadMonitor import LoadMonitor
from .command.CommandManager import CommandManager
from .command.ConsoleSender import ConsoleSender
from .command.defaults.StopCommand import StopCommand
from .command.defaults.ListCommand import ListCommand
from .command.defaults.SayCommand import SayCommand
from .command.defaults.HelpCommand import HelpCommand
from .command.defaults.TpsCommand import TpsCommand
from .command.defaults.AboutCommand import AboutCommand
from .command.defaults.StatusCommand import StatusCommand
from .command.defaults.TrashCommand import TrashCommand
from .command.defaults.GamemodeCommand import GamemodeCommand
from .command.defaults.GiveCommand import GiveCommand
from .command.defaults.TpCommand import TpCommand
from .event.EventBus import EventBus
from .event.ServerStartEvent import ServerStartEvent
from .event.ServerStopEvent import ServerStopEvent
from .plugin.PluginManager import PluginManager


class Server:
    _instance = None

    @classmethod
    def get_instance(cls):
        return cls._instance

    def __init__(self):
        if Server._instance is not None:
            raise RuntimeError("Server already initialized")
        Server._instance = self
        self.logger = get_logger("Server")
        self.running = False
        self.stop_event = threading.Event()
        self.tick_count = 0
        self.start_time = None
        self._last_tps = 20.0
        self._tps_window_start = None
        self._tps_window_ticks = 0
        self._tps_last_time = None
        self._tps_counter = 0

        self.load_monitor = LoadMonitor()

        from .network.raklib.RakNetInterface import RakNetInterface
        self.raknet = RakNetInterface(self, port=19132)

        self.event_bus = EventBus(self)
        self.plugin_manager = PluginManager(self, plugins_dir="plugins")

        self.command_manager = CommandManager(self)
        self.console = ConsoleSender(self)
        self.command_manager.register(StopCommand(self))
        self.command_manager.register(ListCommand(self))
        self.command_manager.register(SayCommand(self))
        self.command_manager.register(HelpCommand(self))
        self.command_manager.register(TpsCommand(self))
        self.command_manager.register(AboutCommand(self))
        self.command_manager.register(StatusCommand(self))
        self.command_manager.register(TrashCommand(self))
        self.command_manager.register(GamemodeCommand(self))
        self.command_manager.register(GiveCommand(self))
        self.command_manager.register(TpCommand(self))


    def start(self):
        self.start_time = time.time()
        self.logger.info("Server starting...")
        self.running = True
        self.stop_event.clear()

        self.plugin_manager.load_all()
        self.event_bus.call(ServerStartEvent())

        self.raknet.preload_spawn_chunks(radius=4)

        threading.Thread(target=self._tick_loop, daemon=True).start()

        elapsed = time.time() - self.start_time
        print(
            f"\n\033[32mDone!\033[0m (\033[33m{elapsed:.2f} s.\033[0m) "
            f"Type \033[36mhelp\033[0m to see commands.\n",
            flush=True,
        )

        try:
            while self.running and not self.stop_event.is_set():
                line = input().strip()
                if not line:
                    continue
                if not line.startswith("/"):
                    line = "/" + line
                self.command_manager.dispatch(self.console, line)
        except (KeyboardInterrupt, EOFError):
            self.logger.info("Received Ctrl+C, stopping...")
            self.stop()
            sys.stdout.flush()
            sys.stderr.flush()
            os._exit(0)

    def _tick_loop(self):
        next_tick = time.perf_counter()
        while self.running and not self.stop_event.is_set():
            next_tick += TARGET_SECONDS_PER_TICK
            now = time.perf_counter()
            if now < next_tick:
                remaining = next_tick - now
                if remaining > 0.002:
                    time.sleep(remaining - 0.001)
            self.tick()
            if time.perf_counter() - next_tick > 0.1:
                next_tick = time.perf_counter()

    def tick(self):
        self.tick_count += 1

        now = time.perf_counter()
        if self._tps_last_time is None:
            self._tps_last_time = now
            self._tps_counter = 0
            self._last_tps = 20.0

        self._tps_counter += 1
        elapsed = now - self._tps_last_time

        if elapsed >= 1.0:
            self._last_tps = self._tps_counter / elapsed
            if 19.0 <= self._last_tps <= 21.0:
                self._last_tps = 20.0
            self.load_monitor.set_tps(self._last_tps)
            self._tps_counter = 0
            self._tps_last_time = now

        self.load_monitor.measure("raknet_tick", self.raknet.tick)

    def get_tps(self):
        return self._last_tps

    def stop(self):
        if not self.running:
            return
        self.running = False
        self.stop_event.set()
        self.event_bus.call(ServerStopEvent())
        self.plugin_manager.disable_all()
        try:
            self.raknet.save_world()
        except Exception as e:
            self.logger.error(f"Failed to save world: {e}")
        self.raknet.close()
        self.logger.info("Server stopped.")