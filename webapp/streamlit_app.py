"""Browser interface for the headless ORBITRACK AI simulation engine."""

from __future__ import annotations

import copy
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.config_manager import apply_disturbance_preset, get_builtin_scenarios
from core.simulation_engine import FrameOutput, SimulationEngine


st.set_page_config(
    page_title="ORBITRACK AI | Mission Control",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root {
        color-scheme: dark;
        --orbit-bg: #07111c;
        --orbit-panel: #0d1b28;
        --orbit-card: #102334;
        --orbit-border: #294155;
        --orbit-text: #e6edf3;
        --orbit-muted: #b7c5d1;
        --orbit-cyan: #52d7e8;
        --orbit-blue: #68aef5;
        --orbit-green: #63d995;
        --orbit-amber: #ffb454;
        --orbit-red: #ff7078;
    }
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        background: var(--orbit-bg);
        color: var(--orbit-text);
    }
    [data-testid="stMainBlockContainer"] { color: var(--orbit-text); }
    [data-testid="stHeader"],
    [data-testid="stToolbar"] { background: rgba(7, 17, 28, .96); }
    [data-testid="stSidebar"] {
        background: #091521;
        border-right: 1px solid var(--orbit-border);
    }
    [data-testid="stSidebar"] > div { background: #091521; }
    h1, h2, h3, h4, h5, h6 { color: #f3f8fc !important; }
    p, li, label, [data-testid="stCaptionContainer"], [data-testid="stMarkdownContainer"] {
        color: var(--orbit-muted);
    }
    [data-testid="stCaptionContainer"] { color: #aab9c7; }
    a { color: var(--orbit-cyan); }
    a:hover { color: #a4eff7; }
    [data-testid="stTabs"] [role="tablist"] {
        gap: .35rem;
        border-bottom: 1px solid var(--orbit-border);
    }
    [data-testid="stTabs"] button[role="tab"] {
        color: var(--orbit-muted);
        border-radius: 7px 7px 0 0;
    }
    [data-testid="stTabs"] button[role="tab"]:hover { color: #f3f8fc; }
    [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
        color: var(--orbit-cyan);
        border-bottom-color: var(--orbit-cyan);
    }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #12283a, #0d1b28);
        border: 1px solid var(--orbit-border);
        border-radius: 10px;
        padding: 14px 16px;
    }
    [data-testid="stMetricLabel"] { color: var(--orbit-muted); }
    [data-testid="stMetricValue"] { color: #f3f8fc; }
    [data-testid="stMetricDelta"] { color: var(--orbit-green); }
    [data-testid="stBaseButton-primary"] {
        background: var(--orbit-cyan);
        border-color: var(--orbit-cyan);
        color: #07111c;
    }
    [data-testid="stBaseButton-primary"]:hover {
        background: #a4eff7;
        border-color: #a4eff7;
        color: #07111c;
    }
    [data-testid="stBaseButton-secondary"],
    [data-testid="stBaseButton-tertiary"] {
        border-color: #3a566b;
        color: var(--orbit-text);
    }
    [data-testid="stBaseButton-secondary"]:hover,
    [data-testid="stBaseButton-tertiary"]:hover {
        border-color: var(--orbit-cyan);
        color: #f3f8fc;
    }
    [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    [data-testid="stNumberInput"] [data-baseweb="input"],
    [data-testid="stTextInput"] [data-baseweb="input"],
    [data-testid="stTextArea"] [data-baseweb="textarea"],
    [data-testid="stDateInput"] [data-baseweb="input"] {
        background: #101f2d;
        border-color: #3a566b;
        color: var(--orbit-text);
    }
    [data-testid="stNumberInput"] input,
    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea,
    [data-testid="stDateInput"] input { color: var(--orbit-text); }
    [data-baseweb="popover"],
    [data-baseweb="menu"],
    ul[role="listbox"] {
        background: #10202e;
        border-color: #3a566b;
    }
    [role="option"] { color: var(--orbit-text); }
    [role="option"]:hover,
    [role="option"][aria-selected="true"] { background: #1d3b50; }
    [data-testid="stSlider"] [role="slider"] {
        background: var(--orbit-cyan);
        border-color: #e6fbff;
    }
    [data-testid="stCheckbox"] label,
    [data-testid="stRadio"] label,
    [data-testid="stToggle"] label { color: var(--orbit-muted); }
    [data-testid="stExpander"],
    [data-testid="stDataFrame"],
    [data-testid="stTable"],
    [data-testid="stJson"],
    [data-testid="stVegaLiteChart"] {
        background: var(--orbit-panel);
        border-color: var(--orbit-border);
        color: var(--orbit-text);
    }
    [data-testid="stAlert"] {
        background: #102334;
        border: 1px solid #31516a;
        color: var(--orbit-text);
    }
    [data-testid="stAlert"][kind="success"] {
        background: #10291f;
        border-color: #26734d;
    }
    [data-testid="stAlert"][kind="warning"] {
        background: #302516;
        border-color: #8c5c20;
    }
    [data-testid="stAlert"][kind="error"] {
        background: #321b21;
        border-color: #8e3945;
    }
    [data-testid="stAlert"][kind="info"] {
        background: #102536;
        border-color: #28627b;
    }
    .mission-status-label {
        color: var(--orbit-muted);
        font-size: .8rem;
        font-weight: 600;
        letter-spacing: .04em;
        margin-bottom: .5rem;
    }
    .mission-state {
        display: inline-flex;
        align-items: center;
        gap: .5rem;
        border: 1px solid currentColor;
        border-radius: 999px;
        padding: .3rem .7rem;
        font-size: 1rem;
        font-weight: 700;
    }
    .mission-state::before {
        content: "";
        width: .5rem;
        height: .5rem;
        border-radius: 50%;
        background: currentColor;
    }
    .mission-state--stable { color: var(--orbit-green); background: #10291f; }
    .mission-state--warning { color: var(--orbit-amber); background: #302516; }
    .mission-state--alert { color: var(--orbit-red); background: #321b21; }
    .mission-state--neutral { color: var(--orbit-cyan); background: #102536; }
    :focus-visible {
        outline: 2px solid var(--orbit-cyan) !important;
        outline-offset: 2px;
    }
    .mission-kicker { color: var(--orbit-cyan); letter-spacing: .16em; font-size: .75rem; }
    .mission-note { color: var(--orbit-muted); font-size: .9rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

SCENARIOS = get_builtin_scenarios()
SCENARIO_NAMES = list(SCENARIOS)


def _web_config(scenario_name: str) -> Dict[str, Any]:
    config = copy.deepcopy(SCENARIOS[scenario_name])
    config["simulation"].update(
        resolution_width=640,
        resolution_height=360,
        target_fps=20,
    )
    return config


def _ensure_engine(scenario_name: str) -> SimulationEngine:
    if (
        "engine" not in st.session_state
        or st.session_state.get("active_scenario") != scenario_name
    ):
        config = _web_config(scenario_name)
        st.session_state.engine = SimulationEngine(config)
        st.session_state.active_scenario = scenario_name
        st.session_state.running = False
        st.session_state.last_output = None
        st.session_state.last_frame_wall_time = None
        st.session_state.target_id = config["targets"]["primary_target_id"]
        st.session_state.disturbance_preset = config["disturbances"]["preset"]
        st.session_state.applied_disturbance_preset = config["disturbances"]["preset"]
        st.session_state.camera_mode = config["camera"]["mode"]
        st.session_state.applied_camera_mode = config["camera"]["mode"]
        st.session_state.manual_pan_deg = config["camera"]["initial_pan_deg"]
        st.session_state.manual_tilt_deg = config["camera"]["initial_tilt_deg"]
    return st.session_state.engine


def _reset_mission() -> None:
    engine = st.session_state.engine
    engine.reset_mission()
    st.session_state.running = False
    st.session_state.last_output = None
    st.session_state.last_frame_wall_time = None
    st.session_state.manual_pan_deg = engine.camera.initial_pan_deg
    st.session_state.manual_tilt_deg = engine.camera.initial_tilt_deg


def _metric_row(values: list[tuple[str, Any]]) -> None:
    columns = st.columns(len(values))
    for column, (label, value) in zip(columns, values):
        if label in {"MISSION STATUS", "LOCK"}:
            if value in {"RUNNING", "LOCKED"}:
                status_class = "mission-state--stable"
            elif value in {"PAUSED", "NO LOCK"}:
                status_class = "mission-state--warning"
            else:
                status_class = "mission-state--neutral"
            column.markdown(
                f'<div class="mission-status-label">{label}</div>'
                f'<div class="mission-state {status_class}">{value}</div>',
                unsafe_allow_html=True,
            )
        else:
            column.metric(label, value)


st.markdown('<div class="mission-kicker">VIRTUAL FSOC · POINTING, ACQUISITION & TRACKING</div>', unsafe_allow_html=True)
st.title("ORBITRACK AI Mission Control")
st.markdown(
    '<div class="mission-note">Software simulation only — no physical camera, gimbal, or optical terminal is connected.</div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Mission Setup")
    selected_scenario = st.selectbox("Mission scenario", SCENARIO_NAMES, key="scenario_name")

engine = _ensure_engine(selected_scenario)

with st.sidebar:
    target_options = {target.id: f"{target.id} · {target.name}" for target in engine.target_gen.targets}
    if st.session_state.target_id not in target_options:
        st.session_state.target_id = engine.config["targets"]["primary_target_id"]
    selected_target = st.selectbox(
        "Primary beacon",
        options=list(target_options),
        format_func=lambda target_id: target_options[target_id],
        key="target_id",
    )
    if selected_target != engine.target_gen.primary_id:
        engine.apply_partial_config({"targets": {"primary_target_id": selected_target}})
        engine.reset_mission()
        st.session_state.running = False
        st.session_state.last_output = None
        st.session_state.last_frame_wall_time = None

    st.subheader("Environment")
    preset_names = ["STABLE", "MODERATE", "SEVERE"]
    selected_preset = st.selectbox("Disturbance preset", preset_names, key="disturbance_preset")
    if selected_preset != st.session_state.applied_disturbance_preset:
        preset_config = apply_disturbance_preset(engine.config, selected_preset)
        engine.apply_partial_config({"disturbances": preset_config["disturbances"]})
        st.session_state.applied_disturbance_preset = selected_preset

    st.subheader("Virtual Camera")
    selected_mode = st.selectbox(
        "Control mode",
        ["AUTONOMOUS", "MANUAL"],
        key="camera_mode",
        format_func=lambda mode: "Autonomous PID" if mode == "AUTONOMOUS" else "Manual",
    )
    if selected_mode != st.session_state.applied_camera_mode:
        engine.apply_partial_config({"camera": {"mode": selected_mode}})
        st.session_state.applied_camera_mode = selected_mode

    if selected_mode == "MANUAL":
        pan = st.slider(
            "Pan angle",
            min_value=float(engine.camera.pan_min_deg),
            max_value=float(engine.camera.pan_max_deg),
            step=0.5,
            key="manual_pan_deg",
        )
        tilt = st.slider(
            "Tilt angle",
            min_value=float(engine.camera.tilt_min_deg),
            max_value=float(engine.camera.tilt_max_deg),
            step=0.5,
            key="manual_tilt_deg",
        )
        engine.camera.set_angles(pan, tilt)

    st.divider()
    start_col, stop_col, reset_col = st.columns(3)
    if start_col.button("Start", type="primary", width="stretch", disabled=st.session_state.running):
        st.session_state.running = True
        st.session_state.last_frame_wall_time = None
    if stop_col.button("Stop", width="stretch", disabled=not st.session_state.running):
        st.session_state.running = False
    reset_col.button("Reset", width="stretch", on_click=_reset_mission)
    st.caption(f"Scenario: {selected_scenario}")
    st.caption(f"Virtual image: {engine.camera.width} × {engine.camera.height} px")


@st.fragment(run_every=0.25 if st.session_state.running else None)
def render_mission() -> None:
    current: Optional[FrameOutput] = st.session_state.last_output
    if st.session_state.running:
        now = time.perf_counter()
        previous = st.session_state.last_frame_wall_time
        wall_dt = 1.0 / engine.target_fps if previous is None else max(1e-4, now - previous)
        st.session_state.last_frame_wall_time = now
        current = engine.step(dt=1.0 / engine.target_fps, wall_dt_s=wall_dt)
        st.session_state.last_output = current
        if current.mission_complete:
            st.session_state.running = False

    metrics = engine.metrics.summary_dict()
    tracking_state = current.tracking.tracker.state if current else "STANDBY"
    status_text = "RUNNING" if st.session_state.running else ("PAUSED" if current else "READY")

    _metric_row(
        [
            ("MISSION STATUS", status_text),
            ("SIM TIME", f"{metrics['simulation_duration_s']:.2f} s"),
            ("PAT STATE", tracking_state),
            ("FRAMES", metrics["total_frames"]),
            ("LOCK", "LOCKED" if current and current.tracking.tracker.is_locked else "NO LOCK"),
        ]
    )

    dashboard, live, detection, camera, environment, analytics = st.tabs(
        [
            "Mission Dashboard",
            "Live Simulation",
            "Beacon Detection & Tracking",
            "Camera Control",
            "Environmental Disturbances",
            "Performance Analytics",
        ]
    )

    with dashboard:
        left, right = st.columns([1.3, 1])
        with left:
            st.subheader("Mission profile")
            st.write(SCENARIOS[selected_scenario]["scenario"]["description"])
            st.caption(
                f"Mission ID: {current.mission_id if current else engine.mission_id} · "
                f"Primary beacon: {engine.target_gen.primary_id} · "
                f"Trajectory: {engine.target_gen.get_primary_target().trajectory}"
            )
            st.info(
                "All frames, detections, control commands, and metrics on this page come from the repository's "
                "headless simulation engine."
            )
        with right:
            st.subheader("Current tracking")
            if current:
                target = current.primary_target_info
                st.write(
                    {
                        "Beacon": f"{target.get('id', '—')} · {target.get('name', '—')}",
                        "In field of view": target.get("in_fov", False),
                        "Ground-truth angular error": f"{current.true_angular_error_deg:.3f}°",
                        "Detection": current.tracking.selected_candidate.label
                        if current.tracking.selected_candidate
                        else "No candidate selected",
                        "Confidence": f"{current.tracking.tracker.confidence:.1%}",
                    }
                )
            else:
                st.caption("Start the mission to render camera frames and populate tracking telemetry.")

    with live:
        st.subheader("Rendered virtual camera")
        if current:
            image_col, raw_col = st.columns(2)
            image_col.image(current.processed_frame[:, :, ::-1].copy(), caption="Processed frame · detector / tracker overlay", width="stretch")
            raw_col.image(current.raw_frame[:, :, ::-1].copy(), caption="Disturbed camera frame", width="stretch")
            st.caption(
                f"Frame {current.frame_index} · {current.proc_time_ms:.1f} ms processing · "
                f"{current.camera_state['mode']} camera mode"
            )
        else:
            st.info("Press Start to begin rendering the live software simulation.")

    with detection:
        st.subheader("OpenCV detection and Kalman estimate")
        if current:
            detection_col, state_col = st.columns([1.2, 1])
            with detection_col:
                if current.mask_frame is not None:
                    st.image(current.mask_frame, caption="Active HSV segmentation mask", clamp=True, width="stretch")
                candidates = [
                    {
                        "Candidate": candidate.label,
                        "X (px)": round(candidate.x_px, 1),
                        "Y (px)": round(candidate.y_px, 1),
                        "Confidence": round(candidate.confidence, 3),
                        "Area (px²)": round(candidate.area_px, 1),
                    }
                    for candidate in current.tracking.detection.candidates
                ]
                st.dataframe(candidates, hide_index=True, width="stretch")
            with state_col:
                tracker = current.tracking.tracker
                _metric_row(
                    [
                        ("TRACKER", tracker.state),
                        ("DETECTIONS", len(current.tracking.detection.candidates)),
                    ]
                )
                st.write(
                    {
                        "Estimated centroid (px)": current.tracking.estimated_xy,
                        "Image velocity (px/s)": (round(tracker.vx_px_s, 2), round(tracker.vy_px_s, 2)),
                        "Covariance trace": round(tracker.covariance_trace, 2),
                        "Frames since detection": tracker.frames_since_detection,
                        "Mean frame brightness": round(current.tracking.detection.mean_brightness, 1),
                    }
                )
        else:
            st.caption("Detection and tracking outputs appear after the first simulation frame.")

    with camera:
        st.subheader("Virtual pan-tilt and PID telemetry")
        camera_state = engine.camera.get_state_dict()
        pan_command = current.tracking.pan_rate_cmd_deg_s if current else 0.0
        tilt_command = current.tracking.tilt_rate_cmd_deg_s if current else 0.0
        _metric_row(
            [
                ("PAN", f"{camera_state['pan_deg']:.2f}°"),
                ("TILT", f"{camera_state['tilt_deg']:.2f}°"),
                ("PAN COMMAND", f"{pan_command:+.2f}°/s"),
                ("TILT COMMAND", f"{tilt_command:+.2f}°/s"),
            ]
        )
        if current:
            st.write(
                {
                    "PID telemetry": current.tracking.pid_telemetry,
                    "Pan / tilt error": (
                        round(current.tracking.pan_error_deg, 3),
                        round(current.tracking.tilt_error_deg, 3),
                    ),
                    "Search sweep active": current.tracking.search_sweep_active,
                    "Mode": camera_state["mode"],
                }
            )
        else:
            st.caption("Use the sidebar to select autonomous PID control or manually set pan and tilt.")

    with environment:
        st.subheader(f"{engine.disturbances.get_summary_dict()['preset']} disturbance profile")
        summary = engine.disturbances.get_summary_dict()
        disturbance_cols = st.columns(4)
        for column, key, title in zip(
            disturbance_cols,
            ("atmospheric", "vibration", "camera_motion", "sensor_noise"),
            ("Atmosphere", "Platform vibration", "Camera motion", "Sensor noise"),
        ):
            details = summary[key]
            column.markdown(f"**{title}**")
            column.write("Enabled" if details["enabled"] else "Disabled")
            column.json(details, expanded=False)
        if current:
            st.write(
                {
                    "Current camera disturbance (pan, tilt)": current.cam_disturbance_deg,
                    "Primary beacon occluded": current.occluded_primary,
                }
            )
        st.caption("Preset parameters are applied to the existing atmospheric, vibration, motion, and sensor-noise models.")

    with analytics:
        st.subheader("Measured mission performance")
        summary = engine.metrics.summary_dict()
        _metric_row(
            [
                ("AVG. TRACKING ERROR", f"{summary['average_tracking_error_deg']:.3f}°"),
                ("RMS TRACKING ERROR", f"{summary['rms_tracking_error_deg']:.3f}°"),
                ("DETECTION RATE", f"{summary['detection_success_rate_pct']:.1f}%"),
                ("LOCK RETENTION", f"{summary['lock_retention_rate_pct']:.1f}%"),
            ]
        )
        _metric_row(
            [
                ("ACQUISITION TIME", f"{summary['beacon_acquisition_time_s']:.2f} s" if summary["beacon_acquisition_time_s"] is not None else "—"),
                ("AVG. PROCESSING", f"{summary['average_processing_time_ms']:.1f} ms"),
                ("AVG. FPS", f"{summary['average_fps']:.1f}"),
                ("TRACKING-LOSS FRAMES", summary["tracking_loss_frames"]),
            ]
        )
        if engine.metrics.times_s:
            error_chart, rate_chart = st.columns(2)
            error_chart.markdown("**Angular error**")
            error_chart.line_chart(
                {
                    "Ground truth (deg)": list(engine.metrics.errors_deg),
                    "CV estimate (deg)": list(engine.metrics.cv_errors_deg),
                }
            )
            rate_chart.markdown("**Frame rate and detection confidence**")
            rate_chart.line_chart(
                {
                    "FPS": list(engine.metrics.fps_history),
                    "Detection confidence": list(engine.metrics.conf_history),
                }
            )
        st.caption(
            "Metrics are calculated from simulation telemetry; they are not hardware measurements or flight validation."
        )


render_mission()
