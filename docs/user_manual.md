# ORBITRACK AI — User Manual

## 1. System Requirements

- **Operating System**: Windows 10/11 (64-bit) — also compatible with Linux/macOS from source.
- **Python**: 3.11+ (tested on 3.12+ / 3.14).
- **Hardware**: Dual-core CPU (quad-core recommended for smooth 1280×720 @ 30 FPS), 4 GB RAM minimum (8 GB recommended), 500 MB free disk space.
- **Network**: None required after installation (100% offline).

## 2. Installation

Using `uv` (recommended):
```powershell
cd ORBITRACK_AI
uv venv --python 3.12 .venv
.venv\Scripts\activate
uv pip install -r requirements.txt
```

Using standard `pip`:
```powershell
cd ORBITRACK_AI
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Launching the Application

From source:
```powershell
python main.py
```

Or double-click the packaged executable `dist/ORBITRACK_AI.exe` if built with `python build_exe.py`.

## 4. Dashboard Navigation

The left mission-control sidebar provides 8 screens:
1. **Mission Dashboard**: App status, tracking/health badges, scenario selector, all 7 mission buttons, 12 KPI telemetry cards, live event console, and active mission profile.
2. **Live Simulation**: Side-by-side **Original Simulated Camera Feed** and **Processed Computer Vision & Tracking Feed**, 2D Sky Pointing Map, live numerical readout, occlusion/kick triggers, primary target selector, and playback/speed controls.
3. **Camera Control**: Switch between `AUTONOMOUS` and `MANUAL` modes, pan/tilt sliders, directional jog pad, resolution/FOV/gimbal limit settings, PID gain tuning, and live P/I/D/CMD telemetry.
4. **Beacon Detection**: Select beacon color profile (`GREEN`, `CYAN`, `RED`, `AMBER`, `WHITE`), fine-tune HSV sliders, morphological/contour filters, view the live post-morphology binary mask, and configure Kalman `Q`/`R`, association gate, and lock thresholds.
5. **Disturbance Configuration**: Apply **Stable**, **Moderate**, or **Severe** presets, toggle and scale Atmospheric Turbulence, Platform Vibrations, Camera Motion, and Sensor Noise independently, or trigger live occlusion/kick events.
6. **Performance Analytics**: Inspect all 15 real-time metrics, 6 live Matplotlib plots (Error, Pan, Tilt, FPS, Confidence, Lock Status), the project-defined internal validation table, and the 3-condition headless benchmark comparator.
7. **Mission Reports**: Export PDF report, CSV telemetry, or JSON summary; save/load JSON simulation configs; and browse the append-only mission history table.
8. **System Information**: Project attribution, baseline parameter table, and scope disclaimer.

## 5. Running a Standard Mission

1. Open **1. Mission Dashboard**.
2. Choose one of the four built-in scenarios:
   - *Basic Target Acquisition*
   - *Continuous Moving Beacon Tracking*
   - *Multi-Target Detection*
   - *Tracking Under Severe Disturbances*
3. Press **Start Simulation**.
4. Switch to **2. Live Simulation** to watch the raw feed, HSV/contour detection overlay, Kalman velocity vector, and Sky Pointing Map.
5. Observe the state badge transition: `SEARCHING` → `ACQUIRING` → `TRACKING [LOCKED]`.
6. Optional: click **Trigger 1s Occlusion** to verify Kalman prediction coasting (`PREDICTING`) and clean reacquisition.

## 6. Configuring Camera, Targets & Disturbances

- **Multi-Target Tracking**: On *Live Simulation*, change **Targets** (1–5) to re-initialize with multiple beacons, then pick the **Primary** target ID. The detector automatically aligns to the primary beacon's HSV profile.
- **Manual Gimbal Steering**: On *Camera Control*, switch Mode to `MANUAL` and use the sliders or jog buttons (`±2°`).
- **Live Disturbance Stress Testing**: On *Disturbance Config*, switch from `STABLE` → `MODERATE` → `SEVERE` during a live run and watch the tracking error plot and FPS/confidence respond immediately.

## 7. Reading Tracking Analytics

- **Lock Retention (%)**: Percentage of frames after first acquisition in which the beacon satisfies both tracking state and `angular_error <= lock_error_deg` for the confirmation window.
- **Detection Success Rate (%)**: Percentage of total frames where OpenCV extracted a valid candidate matching the primary beacon.
- **True Error vs CV Error**: *True Error* is measured geometrically against the simulated target (analytics only). *CV Error* is computed strictly from the detected/estimated pixel coordinate.

## 8. Exporting Reports & Logs

- Every stopped or completed mission is automatically saved in `ORBITRACK_AI/logs/` with a unique Mission ID (`ORB-YYYYMMDD-HHMMSS-xxx_telemetry.csv` and `_summary.json`) and appended to `mission_history.json`.
- Click **Export Report** (Dashboard or Mission Reports) to generate a formatted multi-page PDF with configuration tables, metrics, embedded Matplotlib plots, observations, and event history.

## 9. Troubleshooting

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Target never detected | HSV profile mismatches beacon color | Open *Beacon Detection* and select matching profile or lower `V Low` / `S Low`. |
| Low FPS at 1280×720 | Heavy atmospheric warp + CPU load | Disable refraction warp or select `960 x 540` / `640 x 360` in *Camera Control* and press Reset. |
| Camera oscillates | PID `Kp` too high or `Kd` too low | Lower `Pan/Tilt Kp`, increase `Kd` slightly, and click *Apply PID Gains*. |
| Constant `TARGET LOST` under Severe preset | Extreme jitter/occlusion exceeds coast limit | Increase Kalman `Max Predict Frames` and `Association Gate (px)`. |
| PySide6 import error | Wrong Python environment | Activate `.venv` and confirm `pip install -r requirements.txt`. |
