# ORBITRACK AI

**AI-Assisted Virtual Camera Tracking and Coarse Alignment Simulator for Free Space Optical Communication (FSOC)**

Subtitle: *Virtual FSOC Pointing, Acquisition and Tracking Laboratory*

Developed in response to the ISRO Problem Statement:
> *Development of an AI-Based Virtual Camera Tracking System for Coarse Alignment of Mobile Free Space Optical Communication (FSOC) Terminals*  
> Problem Creator: **Sarim Moin** | Organization: **Indian Space Research Organisation (ISRO)** | Department: **Ministry of Education's Innovation Cell (MIC)**

---

## Features

- **Real 3D Virtual Environment & Perspective Camera**: Right-handed 3D coordinate transforms (world ↔ camera ↔ image plane ↔ pixels), pinhole projection, configurable FOV/resolution/limits, starfield, horizon, celestial reference grid, and 1–5 moving optical beacons (Linear, Circular, Sinusoidal, Random Smooth, Custom).
- **Real OpenCV Beacon Detection**: Processes actual rendered BGR camera frames using Gaussian denoising, adaptive brightness compensation, BGR→HSV segmentation, morphological open/close filtering, contour circularity/area filtering, intensity-weighted sub-pixel centroiding, and confidence scoring.
- **4-State Constant-Velocity Kalman Tracker**: Predicts and updates `[u, v, du/dt, dv/dt]` with gimbal slew compensation, Joseph-form covariance update, innovation gating, and a full 6-state PAT machine (`SEARCHING`, `ACQUIRING`, `TRACKING`, `PREDICTING`, `TARGET LOST`, `REACQUIRING`).
- **Dual-Axis PID Camera Control**: Independent Pan/Tilt PID controllers with anti-windup clamping, derivative low-pass filtering, deadband, output smoothing, velocity limits, manual jog mode, and Lissajous search sweep when lost.
- **Environmental Disturbance Models**: Atmospheric turbulence (beam wander jitter, scintillation, blur, refraction warp), platform vibrations (sinusoidal + random + impulse kicks), camera motion drift/steps, and sensor noise (Gaussian, salt-and-pepper, brightness flicker, temporary occlusion) with **Stable**, **Moderate**, **Severe**, and **Custom** presets.
- **Aerospace Mission-Control Desktop GUI (PySide6)**: 8 navigation screens running simulation on a background `QThread` so the interface never freezes.
- **Real-Time Analytics, Logging & PDF Reporting**: 15 mathematically defined metrics, 6 live Matplotlib charts, append-only CSV/JSON mission logs, mission history viewer, ReportLab PDF report export, and headless 3-condition benchmark comparison.

## Quick Start

```powershell
cd ORBITRACK_AI
uv venv --python 3.12 .venv
.venv\Scripts\activate
uv pip install -r requirements.txt
python main.py
```

(Or with standard Python 3.11+:)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Running Tests

```powershell
pytest -v
```

## Packaging Windows Executable

```powershell
python build_exe.py
```

Outputs `dist/ORBITRACK_AI.exe` using `orbitrack_ai.spec`.

## Project Structure

```
ORBITRACK_AI/
├── main.py                  # Desktop GUI entrypoint
├── requirements.txt         # Open-source offline dependencies
├── build_exe.py             # PyInstaller build helper
├── orbitrack_ai.spec        # PyInstaller spec file
├── config/                  # Default config JSON, validation, presets, 4 scenarios
├── core/                    # 3D math, targets, virtual camera, renderer, engine
├── vision/                  # Preprocessor, HSV beacon detector, localizer, Kalman
├── control/                 # PID controller, pan-tilt controller, tracking manager
├── disturbances/            # Atmospheric, vibration/motion, sensor noise, manager
├── analytics/               # 15 metrics, CSV/JSON logger, PDF reports, benchmark
├── ui/                      # PySide6 dark aerospace mission-control interface
├── tests/                   # Automated pytest unit + end-to-end test suite
├── docs/                    # Technical report, user manual, architecture doc
├── logs/                    # Auto-saved mission CSV/JSON telemetry & history index
├── reports/                 # Exported PDF mission reports
└── assets/                  # Project assets directory
```

## Disclaimer

All parameters in `config/default_config.json` are **configurable project baseline values**, not official ISRO-mandated specifications. All reported performance figures are **software-simulated coarse-alignment metrics**, not hardware-validated laser PAT results. This platform is designed for algorithm validation, research, and demonstration—not live laser transmission or fine optical alignment.
