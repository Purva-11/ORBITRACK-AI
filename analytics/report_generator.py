"""Professional PDF mission report generator using ReportLab and Matplotlib."""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config.config_manager import PROJECT_ROOT


REPORTS_DIR = PROJECT_ROOT / "reports"


def _render_charts_png(time_series: Dict[str, List[float]]) -> Dict[str, bytes]:
    """Generate high-contrast dark-slate analytical charts as PNG bytes."""
    charts: Dict[str, bytes] = {}
    t = time_series.get("times_s", [])
    if not t:
        return charts

    def _save_fig(fig: plt.Figure) -> bytes:
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="#f8fafc")
        plt.close(fig)
        return buf.getvalue()

    # 1. Tracking error & lock status
    fig, ax = plt.subplots(figsize=(7.2, 2.45))
    ax.plot(t, time_series.get("errors_deg", []), color="#0f4c81", linewidth=1.6, label="Angular Error (deg)")
    ax.axhline(1.25, color="#d97706", linestyle="--", linewidth=1.0, label="Lock Threshold")
    ax.fill_between(t, 0, max(1.5, max(time_series.get("errors_deg", [1.0])) * 1.05),
                    where=[v > 0.5 for v in time_series.get("lock_history", [0] * len(t))],
                    color="#10b981", alpha=0.12, label="Locked Region")
    ax.set_title("Tracking Angular Error vs Time", fontsize=10, fontweight="bold")
    ax.set_xlabel("Time (s)", fontsize=8.5)
    ax.set_ylabel("Error (deg)", fontsize=8.5)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5, loc="upper right")
    charts["error"] = _save_fig(fig)

    # 2. Pan / Tilt vs Target Az / El
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 2.35))
    ax1.plot(t, time_series.get("target_az_history", []), color="#64748b", linestyle="--", linewidth=1.2, label="Target Az")
    ax1.plot(t, time_series.get("pan_history", []), color="#0284c7", linewidth=1.5, label="Camera Pan")
    ax1.set_title("Pan Tracking Response", fontsize=9.5, fontweight="bold")
    ax1.set_xlabel("Time (s)", fontsize=8)
    ax1.set_ylabel("Angle (deg)", fontsize=8)
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=7.5)

    ax2.plot(t, time_series.get("target_el_history", []), color="#64748b", linestyle="--", linewidth=1.2, label="Target El")
    ax2.plot(t, time_series.get("tilt_history", []), color="#0d9488", linewidth=1.5, label="Camera Tilt")
    ax2.set_title("Tilt Tracking Response", fontsize=9.5, fontweight="bold")
    ax2.set_xlabel("Time (s)", fontsize=8)
    ax2.set_ylabel("Angle (deg)", fontsize=8)
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=7.5)
    fig.tight_layout()
    charts["angles"] = _save_fig(fig)

    # 3. FPS & Detection confidence
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 2.2))
    ax1.plot(t, time_series.get("fps_history", []), color="#7c3aed", linewidth=1.4)
    ax1.set_title("Processing Frame Rate (FPS)", fontsize=9.5, fontweight="bold")
    ax1.set_xlabel("Time (s)", fontsize=8)
    ax1.set_ylabel("FPS", fontsize=8)
    ax1.grid(True, alpha=0.3)

    ax2.plot(t, [c * 100.0 for c in time_series.get("conf_history", [])], color="#059669", linewidth=1.4)
    ax2.set_title("Detection Confidence (%)", fontsize=9.5, fontweight="bold")
    ax2.set_xlabel("Time (s)", fontsize=8)
    ax2.set_ylabel("Confidence (%)", fontsize=8)
    ax2.set_ylim(-5, 105)
    ax2.grid(True, alpha=0.3)
    fig.tight_layout()
    charts["health"] = _save_fig(fig)

    return charts


def generate_pdf_report(
    output_path: Optional[Path | str],
    mission_id: str,
    config: Dict[str, Any],
    metrics_summary: Dict[str, Any],
    disturbance_summary: Dict[str, Any],
    time_series: Dict[str, List[float]],
    events: List[Dict[str, Any]],
    validation_scores: Optional[Dict[str, Any]] = None,
    outcome: str = "COMPLETED",
) -> Path:
    """Generate a complete multi-page PDF mission report from actual simulation results."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        Image,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(output_path) if output_path else (REPORTS_DIR / f"{mission_id}_mission_report.pdf")
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title=f"ORBITRACK AI Mission Report — {mission_id}",
        author="ORBITRACK AI",
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0c2340")
    cyan = colors.HexColor("#0284c7")
    slate = colors.HexColor("#334155")
    light_bg = colors.HexColor("#f1f5f9")
    border_col = colors.HexColor("#cbd5e1")

    title_style = ParagraphStyle("OrbTitle", parent=styles["Title"], textColor=navy, fontSize=20, spaceAfter=4, alignment=0)
    sub_style = ParagraphStyle("OrbSub", parent=styles["Normal"], textColor=cyan, fontSize=10.5, spaceAfter=10, fontName="Helvetica-Bold")
    h_style = ParagraphStyle("OrbH2", parent=styles["Heading2"], textColor=navy, fontSize=12.5, spaceBefore=12, spaceAfter=5)
    body_style = ParagraphStyle("OrbBody", parent=styles["Normal"], textColor=slate, fontSize=9.2, leading=13, spaceAfter=4)
    small_style = ParagraphStyle("OrbSmall", parent=styles["Normal"], textColor=colors.HexColor("#64748b"), fontSize=7.8, leading=10)

    def _kv_table(rows: List[List[str]], col_widths: Optional[List[float]] = None) -> Table:
        tbl = Table(rows, colWidths=col_widths or [6.5 * cm, 11.2 * cm])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
                    ("GRID", (0, 0), (-1, -1), 0.4, border_col),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
                ]
            )
        )
        return tbl

    story: List[Any] = []

    # Header banner
    story.append(Paragraph("ORBITRACK AI", title_style))
    story.append(Paragraph("Virtual FSOC Pointing, Acquisition &amp; Tracking Laboratory — Mission Report", sub_style))
    story.append(
        Paragraph(
            f"<b>Mission ID:</b> {mission_id} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Outcome:</b> {outcome}",
            body_style,
        )
    )
    story.append(
        Paragraph(
            "ISRO Problem Statement: AI-Based Virtual Camera Tracking System for Coarse Alignment of Mobile FSOC Terminals "
            "(Creator: Sarim Moin, ISRO / MIC). Note: All results below are software-simulated coarse-alignment metrics, "
            "not hardware-validated laser PAT measurements.",
            small_style,
        )
    )
    story.append(Spacer(1, 0.35 * cm))

    # Section 1: Scenario & Configuration
    story.append(Paragraph("1. Mission &amp; System Configuration", h_style))
    cam = config.get("camera", {})
    sim = config.get("simulation", {})
    vis = config.get("vision", {})
    kf = config.get("kalman", {})
    pid = config.get("pid", {})
    tgt = config.get("targets", {})
    scen = config.get("scenario", {})

    cfg_rows = [
        ["Parameter", "Configured Value"],
        ["Scenario", f"{scen.get('name', 'Custom')} — {scen.get('description', '')}"[:120]],
        ["Camera Resolution / FPS Target", f"{sim.get('resolution_width', 1280)} x {sim.get('resolution_height', 720)} px @ {sim.get('target_fps', 30)} FPS"],
        ["Camera Field of View", f"HFOV {cam.get('hfov_deg', 30)} deg x VFOV {cam.get('vfov_deg', 20)} deg"],
        ["Gimbal Limits (Pan / Tilt)", f"Pan [{cam.get('pan_min_deg', -90)}, +{cam.get('pan_max_deg', 90)}] deg | Tilt [{cam.get('tilt_min_deg', -45)}, +{cam.get('tilt_max_deg', 45)}] deg"],
        ["Operating Mode", str(cam.get("mode", "AUTONOMOUS"))],
        ["Target Count / Primary ID", f"{tgt.get('count', 1)} target(s) | Primary: {tgt.get('primary_target_id', 'BCN-01')}"],
        ["Detection Method", f"OpenCV HSV ({vis.get('color_profile', 'GREEN')}), Gaussian k={vis.get('gaussian_kernel', 5)}, Morph Open/Close ({vis.get('morph_open_kernel', 3)}/{vis.get('morph_close_kernel', 5)})"],
        ["Tracking Estimator", f"4-State Constant-Velocity Kalman Filter (Q={kf.get('process_noise', 18)}, R={kf.get('measurement_noise', 3.5)}, Lock <= {kf.get('lock_error_deg', 1.25)} deg)"],
        ["PID Controller (Pan / Tilt)", f"Pan ({pid.get('pan_kp')}, {pid.get('pan_ki')}, {pid.get('pan_kd')}) | Tilt ({pid.get('tilt_kp')}, {pid.get('tilt_ki')}, {pid.get('tilt_kd')})"],
        ["Disturbance Preset", str(disturbance_summary.get("preset", "STABLE"))],
    ]
    story.append(_kv_table(cfg_rows))

    # Section 2: Disturbance Configuration
    story.append(Paragraph("2. Environmental Disturbance Profile", h_style))
    d_rows = [["Disturbance Model", "Enabled", "Intensity", "Key Parameters"]]
    for key, label in [
        ("atmospheric", "Atmospheric Turbulence"),
        ("vibration", "Platform Vibration"),
        ("camera_motion", "Camera Motion"),
        ("sensor_noise", "Sensor / Image Noise"),
    ]:
        blk = disturbance_summary.get(key, {})
        en = "YES" if blk.get("enabled") else "NO"
        inten = f"{float(blk.get('intensity', 0.0)) * 100:.0f}%"
        extra = ", ".join(f"{k}={v}" for k, v in blk.items() if k not in ("enabled", "intensity"))
        d_rows.append([label, en, inten, extra or "—"])
    story.append(_kv_table(d_rows, [4.6 * cm, 2.0 * cm, 2.3 * cm, 8.8 * cm]))

    # Section 3: Performance Metrics
    story.append(Paragraph("3. Measured Performance Metrics", h_style))
    m = metrics_summary
    acq_str = f"{m.get('beacon_acquisition_time_s'):.3f} s" if m.get("beacon_acquisition_time_s") is not None else "Not Acquired"
    reacq_str = f"{m.get('average_reacquisition_time_s'):.3f} s" if m.get("average_reacquisition_time_s") is not None else "N/A (No Loss)"
    m_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Simulation Duration", f"{m.get('simulation_duration_s', 0):.2f} s", "Total Frames", str(m.get("total_frames", 0))],
        ["Average FPS", f"{m.get('average_fps', 0):.2f}", "Minimum / Current FPS", f"{m.get('min_fps', 0):.2f} / {m.get('current_fps', 0):.2f}"],
        ["Acquisition Time", acq_str, "Reacquisition Time", reacq_str],
        ["Average Tracking Error", f"{m.get('average_tracking_error_deg', 0):.3f} deg", "Max Tracking Error", f"{m.get('max_tracking_error_deg', 0):.3f} deg"],
        ["RMS Tracking Error", f"{m.get('rms_tracking_error_deg', 0):.3f} deg", "Final Angular Error", f"{m.get('current_angular_error_deg', 0):.3f} deg"],
        ["Lock Retention Rate", f"{m.get('lock_retention_rate_pct', 0):.2f}%", "Detection Success Rate", f"{m.get('detection_success_rate_pct', 0):.2f}%"],
        ["Avg Processing Time", f"{m.get('average_processing_time_ms', 0):.2f} ms", "Max Processing Time", f"{m.get('max_processing_time_ms', 0):.2f} ms"],
        ["Successful Track Frames", str(m.get("successful_tracking_frames", 0)), "Tracking-Loss Frames", str(m.get("tracking_loss_frames", 0))],
    ]
    mtbl = Table(m_rows, colWidths=[4.9 * cm, 3.9 * cm, 4.9 * cm, 4.0 * cm])
    mtbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
                ("GRID", (0, 0), (-1, -1), 0.4, border_col),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(mtbl)

    # Page 2: Analytical Plots
    charts = _render_charts_png(time_series)
    if charts:
        story.append(PageBreak())
        story.append(Paragraph("4. Analytical Telemetry Plots", h_style))
        for key in ("error", "angles", "health"):
            if key in charts:
                img = Image(io.BytesIO(charts[key]), width=17.4 * cm, height=5.8 * cm)
                story.append(img)
                story.append(Spacer(1, 0.25 * cm))

    # Section 5: Validation Summary, Observations & Recommendations
    story.append(Paragraph("5. Mission Events, Observations &amp; Recommendations", h_style))
    if validation_scores and validation_scores.get("categories"):
        v_rows = [["Internal Validation Category", "Weight", "Score", "Ratio"]]
        for c in validation_scores["categories"]:
            v_rows.append([c["category"], f"{c['weight']:.0f}%", f"{c['score']:.2f}", f"{c['pct']:.1f}%"])
        v_rows.append(["TOTAL (Project-Defined Framework)", "100%", f"{validation_scores['total_score']:.2f}", "—"])
        story.append(_kv_table(v_rows, [8.5 * cm, 2.5 * cm, 3.2 * cm, 3.5 * cm]))
        story.append(Spacer(1, 0.2 * cm))

    # Generate evidence-based observations
    obs: List[str] = []
    if m.get("beacon_acquisition_time_s") is not None:
        obs.append(f"Primary optical beacon was acquired autonomously at t = {m['beacon_acquisition_time_s']:.2f} s.")
    else:
        obs.append("Beacon was not acquired within the executed simulation window; review FOV, initial offset, or HSV threshold.")

    lock_pct = float(m.get("lock_retention_rate_pct", 0.0))
    err_avg = float(m.get("average_tracking_error_deg", 0.0))
    if lock_pct >= 85.0:
        obs.append(f"High lock retention ({lock_pct:.1f}%) with mean angular error {err_avg:.2f} deg demonstrates stable coarse alignment.")
    elif lock_pct >= 55.0:
        obs.append(f"Moderate lock retention ({lock_pct:.1f}%) with mean error {err_avg:.2f} deg; disturbance intensity or PID damping affected stability.")
    else:
        obs.append(f"Low lock retention ({lock_pct:.1f}%) observed; severe disturbances, occlusion, or suboptimal gains caused intermittent loss.")

    if m.get("tracking_loss_events", 0) > 0:
        obs.append(
            f"Recorded {m['tracking_loss_events']} tracking-loss event(s) and {m.get('reacquisition_events', 0)} reacquisition(s)."
        )

    for line in obs:
        story.append(Paragraph(f"&bull; {line}", body_style))

    story.append(Spacer(1, 0.15 * cm))
    story.append(Paragraph("<b>Engineering Recommendations:</b>", body_style))
    recs = [
        "Pair coarse virtual camera tracking with a fine steering mirror (FSM) stage for microradian-level laser alignment in physical deployments.",
        "Tune Kalman process noise (Q) upward for agile maneuvering targets and measurement noise (R) upward under severe atmospheric turbulence.",
        "Validate HSV color thresholds and adaptive brightness margins against real-world optical band-pass filters and solar background clutter.",
    ]
    for r in recs:
        story.append(Paragraph(f"&bull; {r}", body_style))

    if events:
        story.append(Spacer(1, 0.2 * cm))
        story.append(Paragraph("<b>Mission Event Log (latest 10 events):</b>", body_style))
        ev_rows = [["Time (s)", "Event Type", "Description"]]
        for ev in events[-10:]:
            ev_rows.append([f"{ev.get('sim_time_s', 0):.2f}", str(ev.get("type", "")), str(ev.get("description", ""))])
        story.append(_kv_table(ev_rows, [2.4 * cm, 3.8 * cm, 11.5 * cm]))

    def _footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(1.6 * cm, 1.0 * cm, f"ORBITRACK AI v1.0.0 — Mission {mission_id} | Simulated Coarse-Alignment Telemetry")
        canvas.drawRightString(A4[0] - 1.6 * cm, 1.0 * cm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return out
