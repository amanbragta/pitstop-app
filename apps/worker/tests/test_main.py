import threading

import pytest

from worker.main import DEFAULT_TICK_SECONDS, run, tick_seconds


def test_tick_seconds_defaults_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TICK_SECONDS", raising=False)
    assert tick_seconds() == DEFAULT_TICK_SECONDS


def test_tick_seconds_defaults_when_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TICK_SECONDS", "")
    assert tick_seconds() == DEFAULT_TICK_SECONDS


def test_tick_seconds_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TICK_SECONDS", "0.25")
    assert tick_seconds() == 0.25


def test_run_exits_immediately_if_already_stopped() -> None:
    stop = threading.Event()
    stop.set()
    assert run(0.01, stop) == 0


def test_run_ticks_until_stopped() -> None:
    stop = threading.Event()
    threading.Timer(0.05, stop.set).start()
    assert run(0.01, stop) >= 1
