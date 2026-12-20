"""Background Qt threads for non-blocking simulation execution and scenario benchmarking."""

from __future__ import annotations

import copy
import queue
import time
from typing import Any, Callable, Dict, Optional

from PySide6.QtCore import QThread, Signal

from analytics.scenario_evaluator import run_environment_comparison
from core.simulation_engine import FrameOutput, SimulationEngine


class SimulationWorker(QThread):
    """Runs SimulationEngine in a dedicated worker thread to keep the GUI completely responsive."""

    frame_ready = Signal(object)       # FrameOutput
    mission_finished = Signal(dict)    # Finalized mission summary record
    status_changed = Signal(str)       # RUNNING / PAUSED / STOPPED / INITIALIZED / COMPLETE
    error_occurred = Signal(str)

    def __init__(self, engine: SimulationEngine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self._running = False
        self._paused = False
        self._cmd_queue: "queue.Queue[Callable[[SimulationEngine], None]]" = queue.Queue()

    def enqueue(self, fn: Callable[[SimulationEngine], None]) -> None:
        """Thread-safely enqueue a mutation/command to execute on the simulation thread."""
        self._cmd_queue.put(fn)

    def start_sim(self) -> None:
        self._paused = False
        if not self.isRunning():
            self._running = True
            self.start()
        self.status_changed.emit("RUNNING")

    def pause_sim(self) -> None:
        self._paused = True
        self.status_changed.emit("PAUSED")

    def resume_sim(self) -> None:
        self._paused = False
        self.status_changed.emit("RUNNING")

    def stop_sim(self, finalize: bool = True) -> None:
        self._running = False
        self._paused = False
        if self.isRunning():
            self.wait(3000)
        if finalize and self.engine.frame_index > 0:
            rec = self.engine.finalize_mission(outcome="STOPPED_BY_OPERATOR")
            self.mission_finished.emit(rec)
        self.status_changed.emit("STOPPED")

    def is_paused(self) -> bool:
        return self._paused

    def _drain_commands(self) -> None:
        while True:
            try:
                cmd = self._cmd_queue.get_nowait()
            except queue.Empty:
                break
            try:
                cmd(self.engine)
            except Exception as exc:
                self.error_occurred.emit(f"Command error: {exc}")

    def run(self) -> None:
        self.status_changed.emit("RUNNING")
        prev_wall = time.perf_counter()
        try:
            while self._running:
                self._drain_commands()

                if self._paused:
                    time.sleep(0.03)
                    prev_wall = time.perf_counter()
                    continue

                t0 = time.perf_counter()
                wall_dt = max(1e-4, t0 - prev_wall)
                prev_wall = t0

                target_interval = 1.0 / max(1.0, self.engine.target_fps)
                out: FrameOutput = self.engine.step(dt=None, wall_dt_s=wall_dt)
                self.frame_ready.emit(out)

                if out.mission_complete:
                    self._running = False
                    rec = self.engine.finalize_mission(outcome="COMPLETED")
                    self.mission_finished.emit(rec)
                    self.status_changed.emit("COMPLETE")
                    break

                elapsed = time.perf_counter() - t0
                sleep_s = target_interval - elapsed
                if sleep_s > 0.001:
                    time.sleep(sleep_s)
        except Exception as exc:
            self._running = False
            self.error_occurred.emit(str(exc))
            self.status_changed.emit("ERROR")


class ComparisonWorker(QThread):
    """Runs headless Stable vs Moderate vs Severe scenario benchmarks off the GUI thread."""

    progress = Signal(str)
    finished_results = Signal(list)
    error_occurred = Signal(str)

    def __init__(self, base_config: Dict[str, Any], duration_s: float = 12.0, parent=None):
        super().__init__(parent)
        self.base_config = copy.deepcopy(base_config)
        self.duration_s = duration_s

    def run(self) -> None:
        try:
            res = run_environment_comparison(
                base_config=self.base_config,
                duration_s=self.duration_s,
                dt=0.05,
                progress_cb=lambda msg: self.progress.emit(msg),
            )
            self.finished_results.emit(res)
        except Exception as exc:
            self.error_occurred.emit(str(exc))
