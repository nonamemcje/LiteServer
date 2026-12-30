import time
from collections import defaultdict


class LoadMonitor:
    THRESHOLD_MAX = 0.010   # 10 мс
    THRESHOLD_MIN = 0.002   # 2 мс

    def __init__(self):
        self._times = defaultdict(list)
        self._last_tps = 20.0

    def measure(self, name, func, *args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = time.perf_counter() - start
        self._times[name].append(elapsed)
        if len(self._times[name]) > 50:
            self._times[name] = self._times[name][-50:]
        return result

    def set_tps(self, tps):
        self._last_tps = tps

    def _avg(self, name):
        times = self._times.get(name, [])
        if not times:
            return 0.0
        return sum(times) / len(times)

    def get_max_load_process(self):
        return [(n, self._avg(n)) for n in self._times if self._avg(n) >= self.THRESHOLD_MAX]

    def get_normal_load_process(self):
        return [(n, self._avg(n)) for n in self._times if self.THRESHOLD_MIN <= self._avg(n) < self.THRESHOLD_MAX]

    def get_min_load_process(self):
        return [(n, self._avg(n)) for n in self._times if 0 < self._avg(n) < self.THRESHOLD_MIN]

    def get_report(self):
        lines = ["=== Load Monitor ===", f"TPS: {self._last_tps:.2f}"]
        for title, items in (
            ("MAX load (>10 ms)", self.get_max_load_process()),
            ("Normal load (2–10 ms)", self.get_normal_load_process()),
            ("Min load (<2 ms)", self.get_min_load_process()),
        ):
            lines.append(title + ":")
            if not items:
                lines.append("  none")
            else:
                for name, t in sorted(items, key=lambda x: -x[1]):
                    lines.append(f"  {name}: {t*1000:.2f} ms")
        return lines