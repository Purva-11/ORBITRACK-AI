"""Browser interface for the headless ORBITRACK AI simulation engine."""

from __future__ import annotations

import copy
import sys
import tempfile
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
    [data-testid="stRadio"] > label { display: none; }
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] {
        gap: .25rem;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label {
        box-sizing: border-box;
        width: 100%;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: .35rem .55rem;
        color: var(--orbit-muted);
        transition: background-color .15s ease, border-color .15s ease, color .15s ease;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:hover {
        background: #102334;
        border-color: #294155;
        color: #f3f8fc;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) {
        background: #102b3b;
        border-color: #287c91;
        color: var(--orbit-cyan);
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
    @media (max-width: 720px) {
        [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label {
            padding: .28rem .4rem;
            font-size: .9rem;
        }
    }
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
        st.session_state.paused = False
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


def _initialize_session_state() -> None:
    state = st.session_state
    engine = state.get("engine")
    engine_scenario = None
    if engine is not None:
        engine_scenario = next(
            (
                name
                for name, scenario in SCENARIOS.items()
                if scenario["scenario"]["name"]
                == engine.config.get("scenario", {}).get("name")
            ),
            None,
        )

    scenario_name = state.get("active_scenario")
    if scenario_name not in SCENARIOS:
        scenario_name = engine_scenario or state.get("scenario_name")
    if scenario_name not in SCENARIOS:
        scenario_name = SCENARIO_NAMES[0]

    config = engine.config if engine is not None else SCENARIOS[scenario_name]
    camera = engine.camera if engine is not None else None
    defaults = {
        "active_page": NAV_ITEMS[0],
        "scenario_name": scenario_name,
        "active_scenario": scenario_name,
        "running": False,
        "paused": False,
        "last_output": engine.get_last_output() if engine is not None else None,
        "last_frame_wall_time": None,
        "target_id": (
            engine.target_gen.primary_id
            if engine is not None
            else config["targets"]["primary_target_id"]
        ),
        "disturbance_preset": (
            engine.disturbances.preset_name
            if engine is not None
            else config["disturbances"]["preset"]
        ),
        "applied_disturbance_preset": (
            engine.disturbances.preset_name
            if engine is not None
            else config["disturbances"]["preset"]
        ),
        "camera_mode": camera.mode if camera is not None else config["camera"]["mode"],
        "applied_camera_mode": camera.mode if camera is not None else config["camera"]["mode"],
        "manual_pan_deg": (
            camera.pan_deg if camera is not None else config["camera"]["initial_pan_deg"]
        ),
        "manual_tilt_deg": (
            camera.tilt_deg if camera is not None else config["camera"]["initial_tilt_deg"]
        ),
    }
    for key, value in defaults.items():
        if key not in state:
            state[key] = value


def _reset_mission() -> None:
    engine = st.session_state.engine
    engine.reset_mission()
    st.session_state.running = False
    st.session_state.paused = False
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


def _download_bytes(exporter: Any, suffix: str, *args: Any) -> bytes:
    with tempfile.TemporaryDirectory() as temp_dir:
        destination = Path(temp_dir) / f"mission.{suffix}"
        exporter(destination, *args)
        return destination.read_bytes()


NAV_ITEMS = [
    "Mission Dashboard",
    "Live Simulation",
    "Beacon Detection & Tracking",
    "Camera Control",
    "Environmental Disturbances",
    "Performance Analytics",
    "Mission Reports",
    "System Information",
]

_initialize_session_state()

st.markdown('<div class="mission-kicker">VIRTUAL FSOC · POINTING, ACQUISITION & TRACKING</div>', unsafe_allow_html=True)

with st.sidebar:
    st.markdown("## ORBITRACK AI")
    st.caption("FSOC PAT LABORATORY")
    st.subheader("Navigation")
    selected_page = st.radio(
        "Mission sections",
        NAV_ITEMS,
        key="active_page",
        label_visibility="collapsed",
    )
    st.divider()
    st.subheader("Mission Controls")
    selected_scenario = st.selectbox(
        "Target acquisition mode / mission profile",
        SCENARIO_NAMES,
        key="scenario_name",
    )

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
        st.session_state.paused = False
        st.session_state.last_output = None
        st.session_state.last_frame_wall_time = None

    selected_mode = st.selectbox(
        "Camera control mode",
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

    tracking_state = (
        st.session_state.last_output.tracking.tracker.state
        if st.session_state.last_output
        else engine.tracker_mgr.kalman.state
    )
    if engine.sim_time_s >= engine.duration_s:
        mission_status = "COMPLETED"
    elif st.session_state.running:
        mission_status = "RUNNING"
    elif st.session_state.paused:
        mission_status = "PAUSED"
    elif st.session_state.last_output:
        mission_status = "STOPPED"
    else:
        mission_status = "READY"

    st.markdown("**Mission status**")
    mission_status_class = {
        "RUNNING": "mission-state--stable",
        "COMPLETED": "mission-state--stable",
        "PAUSED": "mission-state--warning",
        "STOPPED": "mission-state--warning",
        "READY": "mission-state--neutral",
    }[mission_status]
    st.markdown(
        f'<div class="mission-state {mission_status_class}">{mission_status}</div>',
        unsafe_allow_html=True,
    )
    tracking_class = (
        "mission-state--stable"
        if tracking_state == "TRACKING"
        else "mission-state--alert"
        if tracking_state == "TARGET LOST"
        else "mission-state--warning"
        if tracking_state in {"ACQUIRING", "PREDICTING", "REACQUIRING"}
        else "mission-state--neutral"
    )
    st.caption("Tracking state")
    st.markdown(
        f'<div class="mission-state {tracking_class}">{tracking_state}</div>',
        unsafe_allow_html=True,
    )

    if st.button(
        "Start / Resume",
        type="primary",
        width="stretch",
        disabled=st.session_state.running,
        key="start_mission",
    ):
        if engine.sim_time_s >= engine.duration_s:
            engine.reset_mission()
            st.session_state.last_output = None
        st.session_state.running = True
        st.session_state.paused = False
        st.session_state.last_frame_wall_time = None
    pause_col, stop_col = st.columns(2)
    if pause_col.button(
        "Pause",
        width="stretch",
        disabled=not st.session_state.running,
        key="pause_mission",
    ):
        st.session_state.running = False
        st.session_state.paused = True
    if stop_col.button(
        "Stop",
        width="stretch",
        disabled=not (st.session_state.running or st.session_state.paused),
        key="stop_mission",
    ):
        st.session_state.running = False
        st.session_state.paused = False
    st.button("Reset", width="stretch", on_click=_reset_mission, key="reset_mission")
    st.caption(f"Scenario: {selected_scenario}")
    st.caption(f"Virtual image: {engine.camera.width} × {engine.camera.height} px")
    st.divider()
    st.subheader("Environment")
    selected_preset = st.selectbox(
        "Disturbance preset",
        ["STABLE", "MODERATE", "SEVERE"],
        key="disturbance_preset",
    )
    if selected_preset != st.session_state.applied_disturbance_preset:
        preset_config = apply_disturbance_preset(engine.config, selected_preset)
        engine.apply_partial_config({"disturbances": preset_config["disturbances"]})
        st.session_state.applied_disturbance_preset = selected_preset


@st.fragment(run_every=0.25 if st.session_state.running else None)
def render_page() -> None:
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
            st.session_state.paused = False

    metrics = engine.metrics.summary_dict()
    tracking_state = current.tracking.tracker.state if current else engine.tracker_mgr.kalman.state
    if engine.sim_time_s >= engine.duration_s:
        status_text = "COMPLETED"
    elif st.session_state.running:
        status_text = "RUNNING"
    elif st.session_state.paused:
        status_text = "PAUSED"
    elif current:
        status_text = "STOPPED"
    else:
        status_text = "READY"

    st.title(selected_page)
    st.caption(
        f"Mission {current.mission_id if current else engine.mission_id} · "
        f"{selected_scenario} · {status_text}"
    )

    if selected_page == "Mission Dashboard":
        _metric_row(
            [
                ("MISSION STATUS", status_text),
                ("PAT STATE", tracking_state),
                ("SIM TIME", f"{metrics['simulation_duration_s']:.2f} s"),
                ("FRAMES", metrics["total_frames"]),
                ("LOCK", "LOCKED" if current and current.tracking.tracker.is_locked else "NO LOCK"),
            ]
        )
        left, right = st.columns([1.3, 1])
        with left:
            st.subheader("Mission profile")
            st.write(SCENARIOS[selected_scenario]["scenario"]["description"])
            st.caption(
                f"Primary beacon: {engine.target_gen.primary_id} · "
                f"Trajectory: {engine.target_gen.get_primary_target().trajectory}"
            )
            st.info(
                "Frames, detections, control commands, and metrics are generated by the repository's "
                "headless software simulation; no physical terminal is connected."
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
                st.caption("Start the mission to render frames and populate tracking telemetry.")

    elif selected_page == "Live Simulation":
        st.subheader("Rendered virtual camera")
        if current:
            image_col, raw_col = st.columns(2)
            image_col.image(
                current.processed_frame[:, :, ::-1].copy(),
                caption="Processed frame · detector / tracker overlay",
                width="stretch",
            )
            raw_col.image(
                current.raw_frame[:, :, ::-1].copy(),
                caption="Disturbed camera frame",
                width="stretch",
            )
            st.caption(
                f"Frame {current.frame_index} · {current.proc_time_ms:.1f} ms processing · "
                f"{current.camera_state['mode']} camera mode"
            )
        else:
            st.info("Start the mission to view rendered simulation frames.")

    elif selected_page == "Beacon Detection & Tracking":
        st.subheader("OpenCV detection and Kalman estimate")
        if current:
            detection_col, state_col = st.columns([1.2, 1])
            with detection_col:
                if current.mask_frame is not None:
                    st.image(
                        current.mask_frame,
                        caption="Active HSV segmentation mask",
                        clamp=True,
                        width="stretch",
                    )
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
                        "Image velocity (px/s)": (
                            round(tracker.vx_px_s, 2),
                            round(tracker.vy_px_s, 2),
                        ),
                        "Covariance trace": round(tracker.covariance_trace, 2),
                        "Frames since detection": tracker.frames_since_detection,
                        "Mean frame brightness": round(
                            current.tracking.detection.mean_brightness, 1
                        ),
                    }
                )
        else:
            st.caption("Detection and tracking outputs appear after the first simulation frame.")

    elif selected_page == "Camera Control":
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
            st.caption("Choose autonomous PID control or manual virtual gimbal angles in Mission Controls.")

    elif selected_page == "Environmental Disturbances":
        summary = engine.disturbances.get_summary_dict()
        st.subheader(f"{summary['preset']} disturbance profile")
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
        st.caption("Select a built-in disturbance preset under Mission Controls.")

    elif selected_page == "Performance Analytics":
        st.subheader("Measured mission performance")
        _metric_row(
            [
                ("AVG. TRACKING ERROR", f"{metrics['average_tracking_error_deg']:.3f}°"),
                ("RMS TRACKING ERROR", f"{metrics['rms_tracking_error_deg']:.3f}°"),
                ("DETECTION RATE", f"{metrics['detection_success_rate_pct']:.1f}%"),
                ("LOCK RETENTION", f"{metrics['lock_retention_rate_pct']:.1f}%"),
            ]
        )
        _metric_row(
            [
                (
                    "ACQUISITION TIME",
                    f"{metrics['beacon_acquisition_time_s']:.2f} s"
                    if metrics["beacon_acquisition_time_s"] is not None
                    else "—",
                ),
                ("AVG. PROCESSING", f"{metrics['average_processing_time_ms']:.1f} ms"),
                ("AVG. FPS", f"{metrics['average_fps']:.1f}"),
                ("TRACKING-LOSS FRAMES", metrics["tracking_loss_frames"]),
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
        st.caption("Metrics use simulation telemetry and are not hardware measurements or flight validation.")

    elif selected_page == "Mission Reports":
        st.subheader("Current mission report and telemetry")
        st.write(
            {
                "Mission ID": engine.mission_id,
                "Scenario": engine.config["scenario"]["name"],
                "Outcome": status_text,
                "Metrics": metrics,
                "Disturbances": engine.disturbances.get_summary_dict(),
            }
        )
        history = engine.logger.load_history()
        if history:
            st.markdown("**Recorded mission history**")
            st.dataframe(list(reversed(history)), hide_index=True, width="stretch")
        else:
            st.caption("No previously finalized missions are recorded in this runtime.")
        if engine.metrics.total_frames:
            payload = {
                "mission_id": engine.mission_id,
                "scenario_name": engine.config["scenario"]["name"],
                "outcome": status_text,
                "metrics": metrics,
                "disturbances": engine.disturbances.get_summary_dict(),
                "configuration": engine.config,
                "events": [
                    {
                        "sim_time_s": event.sim_time_s,
                        "event_type": event.event_type,
                        "description": event.description,
                    }
                    for event in engine.metrics.events
                ],
            }
            csv_col, json_col = st.columns(2)
            csv_col.download_button(
                "Download mission telemetry CSV",
                data=_download_bytes(engine.logger.export_csv, "csv"),
                file_name=f"{engine.mission_id}_telemetry.csv",
                mime="text/csv",
                width="stretch",
            )
            json_col.download_button(
                "Download mission summary JSON",
                data=_download_bytes(engine.logger.export_json, "json", payload),
                file_name=f"{engine.mission_id}_summary.json",
                mime="application/json",
                width="stretch",
            )
        else:
            st.info("Run at least one simulation frame to create downloadable mission telemetry.")
        st.warning("PDF report export and configuration file management remain desktop-only.")

    elif selected_page == "System Information":
        st.subheader(engine.config["app"]["subtitle"])
        st.write(
            {
                "Application": engine.config["app"]["name"],
                "Application version": engine.config["app"]["version"],
                "Mission scenario": engine.config["scenario"]["name"],
                "Simulation mode": "Software-only virtual camera; no hardware connected",
                "Python version": sys.version.split()[0],
                "Streamlit version": st.__version__,
            }
        )
        st.markdown("**Active simulation configuration**")
        st.write(
            {
                "Virtual image resolution": (
                    f"{engine.camera.width} × {engine.camera.height} px"
                ),
                "Target frame rate": engine.target_fps,
                "Camera FOV": (
                    f"{engine.camera.hfov_deg:.1f}° H × {engine.camera.vfov_deg:.1f}° V"
                ),
                "Pan limits": (
                    engine.camera.pan_min_deg,
                    engine.camera.pan_max_deg,
                ),
                "Tilt limits": (
                    engine.camera.tilt_min_deg,
                    engine.camera.tilt_max_deg,
                ),
                "Beacon count": len(engine.target_gen.targets),
                "Primary beacon": engine.target_gen.primary_id,
                "Disturbance preset": engine.disturbances.preset_name,
            }
        )
        st.markdown("**Active software components**")
        st.write(
            {
                "Scene renderer": type(engine.renderer).__name__,
                "OpenCV detector": type(engine.tracker_mgr.detector).__name__,
                "Kalman tracker": type(engine.tracker_mgr.kalman).__name__,
                "Pan-tilt controller": type(engine.tracker_mgr.controller).__name__,
                "Disturbance manager": type(engine.disturbances).__name__,
                "Performance metrics": type(engine.metrics).__name__,
            }
        )
        st.info(engine.config["app"]["baseline_note"])
        st.warning(
            "This software simulation is not hardware-validated and does not provide live laser transmission "
            "or fine optical alignment."
        )


render_page()
