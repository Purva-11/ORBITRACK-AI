# ORBITRACK AI Streamlit deployment

This is a browser-accessible front end for the repository's existing headless
simulation engine. It reuses the 3D scene renderer, OpenCV beacon detector,
Kalman tracker, PID camera controller, environmental disturbances, and
performance metrics. It does not import the desktop UI or require PySide6.

## Run locally

From the repository root, install the web app dependencies and launch the app:

```bash
python -m pip install -r webapp/requirements.txt
python -m streamlit run webapp/streamlit_app.py
```

The exact Streamlit entrypoint is **`webapp/streamlit_app.py`**.

## Deploy on Streamlit Community Cloud

1. Push this repository to a public GitHub repository.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app
   from the repository and select the `purva-11-web-deployment` branch.
3. Set the **Main file path** to `webapp/streamlit_app.py`.
4. Deploy. The app's compatible dependencies are in
   `webapp/requirements.txt`, alongside the entrypoint.

The app starts at a reduced 640 × 360 virtual camera resolution for browser
performance. Use the sidebar to choose a built-in scenario, select the primary
beacon, apply a Stable/Moderate/Severe disturbance preset, start/stop/reset the
mission, and switch between autonomous PID control and manual virtual gimbal
angles.

All displayed frames, detections, controls, and analytics are outputs from the
software simulation. No physical hardware is connected, and the figures are not
hardware-validated. No live deployment URL is claimed until the deployed app is
opened and tested.
