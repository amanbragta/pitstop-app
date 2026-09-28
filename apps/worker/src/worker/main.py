"""A placeholder worker: logs a tick on an interval until told to stop."""

import logging
import os
import signal
import threading
from types import FrameType

log = logging.getLogger("worker")

_shutdown = threading.Event()

DEFAULT_TICK_SECONDS = 5.0


def tick_seconds() -> float:
    """Poll interval from TICK_SECONDS. Unset *or empty* falls back to the default."""
    raw = os.environ.get("TICK_SECONDS")
    if not raw:
        return DEFAULT_TICK_SECONDS
    return float(raw)


def _on_signal(signum: int, _frame: FrameType | None) -> None:
    log.info("received %s, shutting down", signal.Signals(signum).name)
    _shutdown.set()


def run(interval: float, stop: threading.Event) -> int:
    """Tick until stop is set. Returns how many ticks happened."""
    ticks = 0
    while not stop.is_set():
        ticks += 1
        log.info("tick %d", ticks)
        stop.wait(interval)
    return ticks


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)

    interval = tick_seconds()
    log.info("worker starting, interval=%ss", interval)
    ticks = run(interval, _shutdown)
    log.info("worker stopped cleanly after %d ticks", ticks)
