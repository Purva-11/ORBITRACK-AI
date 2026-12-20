# ORBITRACK AI — System Architecture

## Architectural Overview

ORBITRACK AI strictly separates physics simulation, environmental disturbances, computer vision, state estimation, closed-loop control, analytics, and the Qt desktop GUI. The simulation engine (`core/simulation_engine.py`) has **zero GUI dependencies**, enabling deterministic headless testing, automated benchmarking, and thread-safe execution inside PySide6's `QThread` worker.

```mermaid
flowchart LR
    subgraph SIM["Simulation Core (core/)"]
        TG["TargetGenerator\n(1-5 3D Beacons)"]
        VC["VirtualCamera\n(Pan-Tilt Gimbal)"]
        SR["SceneRenderer\n(Stars, Horizon, Beacons)"]
    end

    subgraph DIST["Disturbances (disturbances/)"]
        AT["AtmosphericTurbulence\n(Wander, Scint, Blur, Warp)"]
        VB["VibrationAndMotionModel\n(Sinusoid, Jitter, Drift, Step)"]
        SN["SensorNoiseModel\n(Gaussian, S&P, Occlusion)"]
    end

    subgraph VIS["Vision & Estimation (vision/)"]
        PP["ImagePreprocessor\n(Gaussian, Adaptive V, HSV)"]
        BD["BeaconDetector\n(Mask, Morph, Contours, Centroid)"]
        TL["TargetLocalizer\n(Innovation Gate, Scoring)"]
        KF["KalmanTracker\n(4-State CV + 6-State FSM)"]
    end

    subgraph CTRL["Control Loop (control/)"]
        PID["PanTiltController\n(Dual-Axis PID + Anti-Windup)"]
        TM["TrackingManager\n(Slew Comp + Search Sweep)"]
    end

    subgraph ANA["Analytics & Logging (analytics/)"]
        PM["PerformanceMetrics\n(15 Live Metrics)"]
        DL["DataLogger\n(CSV/JSON Append-Only)"]
        RG["ReportGenerator\n(ReportLab PDF + Plots)"]
    end

    TG --> SR
    VB -->|d_pan, d_tilt| VC
    AT -->|wander, scint| SR
    SN -->|occlusion| SR
    VC --> SR
    SR -->|raw BGR frame| AT
    AT --> SN
    SN -->|corrupted frame| PP --> BD --> TL --> KF
    KF -->|pan/tilt err| PID -->|rate cmd| VC
    KF --> TM
    TM --> PM
    PM --> DL --> RG
```

## Threading & Data Flow

1. **GUI Thread (`ui/main_window.py`)**: Renders Qt widgets, plots Matplotlib charts, handles operator inputs. Never runs frame rendering or OpenCV loops directly.
2. **Simulation Worker Thread (`ui/worker.py::SimulationWorker`)**: Owns the discrete time-step loop (`SimulationEngine.step()`). Commands from UI controls (manual jog, PID tuning, disturbance slider changes, occlusion trigger) are passed through a thread-safe `queue.Queue`.
3. **Frame Delivery**: Each completed step emits `frame_ready(FrameOutput)` to update only the dashboard KPIs and currently visible panel (preventing unnecessary image conversions or chart redraws on hidden tabs).
4. **Comparison Worker (`ComparisonWorker`)**: Executes headless Stable vs Moderate vs Severe benchmarks in a separate `QThread` so the GUI stays fully responsive.

## Coordinate Convention

- **World frame**: Right-handed; `+X` East/Right, `+Y` Up, `+Z` Forward (nominal boresight at `pan=0°, tilt=0°`).
- **Camera rotation**: `p_cam = R(pan, tilt) @ p_world` with orthonormal rows `[right; up; forward]` and zero roll.
- **Image plane**: Pinhole perspective projection with `fx = (W/2) / tan(HFOV/2)` and `fy = (H/2) / tan(VFOV/2)`.
- **Pixel-to-angle inversion**: Maps detected centroid `(u, v)` back to `(Δpan, Δtilt)` relative to camera boresight so positive error always commands the gimbal toward the beacon.

## Data Isolation Guarantee

`SimulationEngine` computes `true_angular_error_deg` from ground-truth beacon coordinates **strictly for performance analytics and validation logging**. Neither `BeaconDetector`, `TargetLocalizer`, `KalmanTracker`, nor `PanTiltController` ever receives ground-truth target positions.
