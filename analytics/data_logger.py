"""Automatic mission logging (CSV & JSON) and mission history index management."""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.config_manager import PROJECT_ROOT


LOGS_DIR = PROJECT_ROOT / "logs"
HISTORY_INDEX_PATH = LOGS_DIR / "mission_history.json"


def generate_mission_id() -> str:
    """Create a unique, chronological mission ID."""
    return "ORB-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:19]


class DataLogger:
    """Records per-frame CSV telemetry and per-mission JSON summaries without overwriting history."""

    CSV_HEADERS = [
        "sim_time_s",
        "pan_deg",
        "tilt_deg",
        "target_az_deg",
        "target_el_deg",
        "tracking_state",
        "detected",
        "is_locked",
        "det_confidence",
        "true_error_deg",
        "cv_error_deg",
        "pan_cmd_deg_s",
        "tilt_cmd_deg_s",
        "fps",
        "proc_time_ms",
    ]

    def __init__(self, logs_dir: Path | str | None = None):
        self.logs_dir = Path(logs_dir) if logs_dir else LOGS_DIR
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.history_path = self.logs_dir / "mission_history.json"
        self.mission_id: str = ""
        self.started_at: str = ""
        self.csv_path: Optional[Path] = None
        self.json_path: Optional[Path] = None
        self._frame_rows: List[Dict[str, Any]] = []

    def start_mission(self, mission_id: Optional[str] = None) -> str:
        self.mission_id = mission_id or generate_mission_id()
        self.started_at = datetime.now().isoformat(timespec="seconds")
        self._frame_rows = []
        self.csv_path = self.logs_dir / f"{self.mission_id}_telemetry.csv"
        self.json_path = self.logs_dir / f"{self.mission_id}_summary.json"
        return self.mission_id

    def log_frame(self, row: Dict[str, Any]) -> None:
        self._frame_rows.append(row)

    def finalize_mission(
        self,
        config: Dict[str, Any],
        metrics_summary: Dict[str, Any],
        disturbance_summary: Dict[str, Any],
        events: List[Dict[str, Any]],
        validation_scores: Optional[Dict[str, Any]] = None,
        outcome: str = "COMPLETED",
    ) -> Dict[str, Any]:
        """Persist unique CSV + JSON mission logs and append to mission history index."""
        if not self.mission_id:
            self.start_mission()

        # Ensure uniqueness even if finalized twice in the same millisecond
        base_csv = self.logs_dir / f"{self.mission_id}_telemetry.csv"
        base_json = self.logs_dir / f"{self.mission_id}_summary.json"
        counter = 1
        while base_json.exists():
            base_csv = self.logs_dir / f"{self.mission_id}_{counter}_telemetry.csv"
            base_json = self.logs_dir / f"{self.mission_id}_{counter}_summary.json"
            counter += 1
        self.csv_path = base_csv
        self.json_path = base_json

        # Write frame-level CSV
        with open(self.csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.CSV_HEADERS)
            writer.writeheader()
            for r in self._frame_rows:
                writer.writerow({k: r.get(k, "") for k in self.CSV_HEADERS})

        record: Dict[str, Any] = {
            "mission_id": self.mission_id,
            "timestamp": self.started_at,
            "completed_at": datetime.now().isoformat(timespec="seconds"),
            "scenario_name": config.get("scenario", {}).get("name", "Custom Scenario"),
            "outcome": outcome,
            "metrics": metrics_summary,
            "disturbances": disturbance_summary,
            "configuration": config,
            "events": events,
            "validation": validation_scores or {},
            "csv_path": str(self.csv_path),
            "json_path": str(self.json_path),
        }

        with open(self.json_path, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2)

        self._append_history_index(record)
        return record

    def _append_history_index(self, record: Dict[str, Any]) -> None:
        history = self.load_history()
        summary_entry = {
            "mission_id": record["mission_id"],
            "timestamp": record["timestamp"],
            "scenario_name": record["scenario_name"],
            "outcome": record["outcome"],
            "duration_s": record["metrics"].get("simulation_duration_s", 0.0),
            "frames": record["metrics"].get("total_frames", 0),
            "avg_fps": record["metrics"].get("average_fps", 0.0),
            "avg_error_deg": record["metrics"].get("average_tracking_error_deg", 0.0),
            "lock_retention_pct": record["metrics"].get("lock_retention_rate_pct", 0.0),
            "detection_rate_pct": record["metrics"].get("detection_success_rate_pct", 0.0),
            "disturbance_preset": record["disturbances"].get("preset", "STABLE"),
            "csv_path": record["csv_path"],
            "json_path": record["json_path"],
        }
        history.append(summary_entry)
        with open(self.history_path, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)

    def load_history(self) -> List[Dict[str, Any]]:
        if not self.history_path.exists():
            return []
        try:
            with open(self.history_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def export_csv(self, destination: Path | str) -> Path:
        out = Path(destination)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.CSV_HEADERS)
            writer.writeheader()
            for r in self._frame_rows:
                writer.writerow({k: r.get(k, "") for k in self.CSV_HEADERS})
        return out

    def export_json(self, destination: Path | str, payload: Dict[str, Any]) -> Path:
        out = Path(destination)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        return out
