"""Performance Analytics, Live Charts, Internal Validation Rubric, and Scenario Comparison view."""

from __future__ import annotations

from typing import Any, Callable, Dict, List

from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from analytics.performance_metrics import PerformanceMetrics
from ui.components import LiveTelemetryCharts, SectionHeader
from ui.theme import PALETTE


class AnalyticsPanel(QWidget):
    """Displays all 15 live metrics, 6 Matplotlib plots, validation scores, and benchmark comparison."""

    def __init__(self, callbacks: Dict[str, Callable], parent=None):
        super().__init__(parent)
        self.callbacks = callbacks
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        layout.addWidget(
            SectionHeader(
                "Performance Analytics & Validation",
                "Real-time telemetry metrics, 6 analytical charts, internal validation scoring, and multi-condition benchmarking.",
            )
        )

        # All 15 metrics table
        m_grp = QGroupBox("REAL-TIME PERFORMANCE METRICS (15 TRACKED INDICATORS)")
        ml = QVBoxLayout(m_grp)
        self.tbl_metrics = QTableWidget(5, 6)
        self.tbl_metrics.setHorizontalHeaderLabels(["Metric", "Value", "Metric", "Value", "Metric", "Value"])
        self.tbl_metrics.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_metrics.verticalHeader().setVisible(False)
        self.tbl_metrics.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_metrics.setFixedHeight(178)
        ml.addWidget(self.tbl_metrics)
        layout.addWidget(m_grp)

        # Embedded live charts
        chart_grp = QGroupBox("REAL-TIME ANALYTICAL TELEMETRY CHARTS")
        cl = QVBoxLayout(chart_grp)
        self.charts = LiveTelemetryCharts()
        self.charts.setMinimumHeight(490)
        cl.addWidget(self.charts)
        layout.addWidget(chart_grp)

        # Validation framework table
        val_grp = QGroupBox("INTERNAL VALIDATION FRAMEWORK (PROJECT-DEFINED, NOT OFFICIAL ISRO RUBRIC)")
        vl = QVBoxLayout(val_grp)
        self.tbl_validation = QTableWidget(7, 4)
        self.tbl_validation.setHorizontalHeaderLabels(["Evaluation Category", "Weight", "Measured Score", "Completion %"])
        self.tbl_validation.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_validation.verticalHeader().setVisible(False)
        self.tbl_validation.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_validation.setFixedHeight(230)
        vl.addWidget(self.tbl_validation)
        layout.addWidget(val_grp)

        # Scenario comparison runner (Stable vs Moderate vs Severe)
        cmp_grp = QGroupBox("SCENARIO COMPARISON: STABLE vs MODERATE vs SEVERE")
        cmpl = QVBoxLayout(cmp_grp)
        btn_row = QHBoxLayout()
        self.btn_compare = QPushButton("Run Headless 3-Condition Benchmark")
        self.btn_compare.setObjectName("PrimaryBtn")
        self.btn_compare.clicked.connect(lambda: self.callbacks["on_run_comparison"]())
        self.lbl_cmp_status = QLabel("Compares identical target trajectory across Stable, Moderate, and Severe presets.")
        self.lbl_cmp_status.setStyleSheet(f"font-size: 11px; color: {PALETTE['text_secondary']};")
        btn_row.addWidget(self.btn_compare)
        btn_row.addWidget(self.lbl_cmp_status, stretch=1)
        cmpl.addLayout(btn_row)

        self.tbl_compare = QTableWidget(3, 8)
        self.tbl_compare.setHorizontalHeaderLabels(
            ["Environment", "Acq Time (s)", "Avg Error (°)", "Max Error (°)", "Lock Ret. (%)", "Detect (%)", "Avg FPS", "Score"]
        )
        self.tbl_compare.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_compare.verticalHeader().setVisible(False)
        self.tbl_compare.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_compare.setFixedHeight(126)
        cmpl.addWidget(self.tbl_compare)
        layout.addWidget(cmp_grp)

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def update_from_metrics(self, metrics: PerformanceMetrics, lock_threshold_deg: float = 1.25, redraw_charts: bool = True) -> None:
        m = metrics.summary_dict()
        acq = f"{m['beacon_acquisition_time_s']:.3f} s" if m["beacon_acquisition_time_s"] is not None else "Pending"
        reacq = f"{m['average_reacquisition_time_s']:.3f} s" if m["average_reacquisition_time_s"] is not None else "N/A"

        pairs = [
            ("1. Sim Duration", f"{m['simulation_duration_s']:.2f} s"),
            ("2. Average FPS", f"{m['average_fps']:.2f}"),
            ("3. Current FPS", f"{m['current_fps']:.2f}"),
            ("4. Minimum FPS", f"{m['min_fps']:.2f}"),
            ("5. Acquisition Time", acq),
            ("6. Avg Track Error", f"{m['average_tracking_error_deg']:.3f}°"),
            ("7. Max Track Error", f"{m['max_tracking_error_deg']:.3f}°"),
            ("8. Current Ang. Error", f"{m['current_angular_error_deg']:.3f}°"),
            ("9. Lock Retention", f"{m['lock_retention_rate_pct']:.2f}%"),
            ("10. Detection Rate", f"{m['detection_success_rate_pct']:.2f}%"),
            ("11. Reacq. Time", reacq),
            ("12. Avg Proc Time", f"{m['average_processing_time_ms']:.2f} ms"),
            ("13. Max Proc Time", f"{m['max_processing_time_ms']:.2f} ms"),
            ("14. Track Frames", str(m["successful_tracking_frames"])),
            ("15. Loss Frames", str(m["tracking_loss_frames"])),
        ]
        for idx, (label, val) in enumerate(pairs):
            r = idx // 3
            c = (idx % 3) * 2
            self.tbl_metrics.setItem(r, c, QTableWidgetItem(label))
            self.tbl_metrics.setItem(r, c + 1, QTableWidgetItem(val))

        val = metrics.compute_validation_scores()
        cats = val.get("categories", [])
        for i, row in enumerate(cats):
            self.tbl_validation.setItem(i, 0, QTableWidgetItem(row["category"]))
            self.tbl_validation.setItem(i, 1, QTableWidgetItem(f"{row['weight']:.0f}%"))
            self.tbl_validation.setItem(i, 2, QTableWidgetItem(f"{row['score']:.2f}"))
            self.tbl_validation.setItem(i, 3, QTableWidgetItem(f"{row['pct']:.1f}%"))
        if cats:
            self.tbl_validation.setItem(6, 0, QTableWidgetItem("TOTAL (Derived Score)"))
            self.tbl_validation.setItem(6, 1, QTableWidgetItem("100%"))
            self.tbl_validation.setItem(6, 2, QTableWidgetItem(f"{val['total_score']:.2f} / 100"))
            self.tbl_validation.setItem(6, 3, QTableWidgetItem(f"{val['total_score']:.1f}%"))

        if redraw_charts:
            self.charts.update_from_metrics(metrics, lock_threshold_deg=lock_threshold_deg)

    def clear_display(self) -> None:
        self.charts.clear_charts()
        self.tbl_metrics.clearContents()

    def set_comparison_results(self, results: List[Dict[str, Any]]) -> None:
        self.btn_compare.setEnabled(True)
        self.lbl_cmp_status.setText("Benchmark complete (640x360 headless comparison across identical trajectories).")
        for i, r in enumerate(results[:3]):
            acq = f"{r['acquisition_time_s']:.2f}" if r["acquisition_time_s"] is not None else "N/A"
            vals = [
                r["preset"],
                acq,
                f"{r['avg_error_deg']:.3f}",
                f"{r['max_error_deg']:.3f}",
                f"{r['lock_retention_pct']:.1f}%",
                f"{r['detection_rate_pct']:.1f}%",
                f"{r['avg_fps']:.1f}",
                f"{r['validation_score']:.1f}",
            ]
            for c, txt in enumerate(vals):
                self.tbl_compare.setItem(i, c, QTableWidgetItem(txt))
