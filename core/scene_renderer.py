"""3D-to-2D virtual scene renderer generating realistic optical camera frames (BGR uint8)."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .coordinate_system import pixel_radius_for_object, spherical_to_world
from .target_generator import BeaconTarget
from .virtual_camera import VirtualCamera


class SceneRenderer:
    """Renders background starfield, celestial reference grid, horizon, and glowing 3D beacons."""

    def __init__(self, sim_cfg: Dict[str, Any], seed: int = 42):
        self.star_count = int(sim_cfg.get("star_count", 260))
        self.show_grid = bool(sim_cfg.get("show_grid", True))
        self.show_horizon = bool(sim_cfg.get("show_horizon", True))
        self.rng = np.random.default_rng(seed)
        self._star_xyz: np.ndarray = np.empty((0, 3), dtype=np.float64)
        self._star_brightness: np.ndarray = np.empty(0, dtype=np.float64)
        self._star_radius: np.ndarray = np.empty(0, dtype=np.int32)
        self._star_tint: np.ndarray = np.empty((0, 3), dtype=np.float64)
        self._generate_starfield(seed)

    def _generate_starfield(self, seed: int) -> None:
        self.rng = np.random.default_rng(seed)
        # Distribute stars across [-110, 110] deg azimuth and [-60, 60] deg elevation
        az = self.rng.uniform(-110.0, 110.0, size=self.star_count)
        el = self.rng.uniform(-60.0, 60.0, size=self.star_count)
        pts = [spherical_to_world(float(a), float(e), 500.0) for a, e in zip(az, el)]
        self._star_xyz = np.array(pts, dtype=np.float64) if pts else np.empty((0, 3), dtype=np.float64)
        self._star_brightness = self.rng.uniform(55.0, 195.0, size=self.star_count)
        self._star_radius = self.rng.choice([1, 1, 1, 2], size=self.star_count)
        # Subtle warm/cool star tints (kept desaturated so they don't fool HSV beacon color masks)
        tints = self.rng.uniform(0.88, 1.0, size=(self.star_count, 3))
        self._star_tint = tints

    def reset(self, seed: int = 42) -> None:
        self._generate_starfield(seed)

    def render(
        self,
        camera: VirtualCamera,
        targets: List[BeaconTarget],
        scintillation_factors: Optional[Dict[str, float]] = None,
        beacon_jitter_px: Optional[Tuple[float, float]] = None,
        occluded_ids: Optional[set[str]] = None,
    ) -> np.ndarray:
        """Render the raw virtual optical camera frame (H x W x 3 uint8 BGR)."""
        w, h = camera.width, camera.height
        # Deep orbital/night-sky gradient background
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        frame[:, :, 0] = 18  # B
        frame[:, :, 1] = 11  # G
        frame[:, :, 2] = 6   # R

        # Subtle vertical atmospheric sky glow near horizon
        if self.show_horizon:
            self._draw_horizon(frame, camera)

        # Celestial azimuth/elevation reference grid
        if self.show_grid:
            self._draw_reference_grid(frame, camera)

        # Render background stars (projected through camera orientation)
        self._draw_stars(frame, camera)

        # Render 3D optical beacons with radial Gaussian halo + bright saturated core
        scint = scintillation_factors or {}
        occl = occluded_ids or set()
        jx, jy = beacon_jitter_px if beacon_jitter_px is not None else (0.0, 0.0)

        for target in targets:
            if target.id in occl:
                continue
            proj = camera.project(target.position_xyz, use_effective_pose=True)
            if not proj.in_front:
                continue
            u = proj.u_px + jx
            v = proj.v_px + jy
            app_r = pixel_radius_for_object(target.radius_m, proj.z_cam, w, camera.hfov_deg)
            margin = app_r * 5.0 + 25.0
            if u < -margin or u > w + margin or v < -margin or v > h + margin:
                continue
            gain = float(np.clip(scint.get(target.id, 1.0), 0.15, 1.45)) * target.intensity
            self._draw_beacon(frame, u, v, app_r, target.bgr_color, gain)

        return frame

    def _draw_horizon(self, frame: np.ndarray, camera: VirtualCamera) -> None:
        h, w = frame.shape[:2]
        pts = []
        az_min, az_max, _, _ = camera.get_fov_bounds()
        az_start = math.floor(az_min / 2.0) * 2.0 - 4.0
        az_end = math.ceil(az_max / 2.0) * 2.0 + 4.0
        for az in np.linspace(az_start, az_end, 24):
            p = spherical_to_world(float(az), 0.0, 500.0)
            proj = camera.project(p, use_effective_pose=True)
            if proj.in_front:
                pts.append((int(round(proj.u_px)), int(round(proj.v_px))))
        if len(pts) >= 2:
            arr = np.array(pts, dtype=np.int32).reshape((-1, 1, 2))
            cv2.polylines(frame, [arr], False, (48, 34, 22), 1, cv2.LINE_AA)

    def _draw_reference_grid(self, frame: np.ndarray, camera: VirtualCamera) -> None:
        h, w = frame.shape[:2]
        az_min, az_max, el_min, el_max = camera.get_fov_bounds()
        grid_step = 10.0
        az_lo = math.floor((az_min - 5.0) / grid_step) * grid_step
        az_hi = math.ceil((az_max + 5.0) / grid_step) * grid_step
        el_lo = math.floor((el_min - 5.0) / grid_step) * grid_step
        el_hi = math.ceil((el_max + 5.0) / grid_step) * grid_step

        grid_color = (34, 26, 18)
        for az in np.arange(az_lo, az_hi + 0.1, grid_step):
            pts = []
            for el in np.linspace(max(-80.0, el_lo), min(80.0, el_hi), 10):
                proj = camera.project(spherical_to_world(float(az), float(el), 500.0), use_effective_pose=True)
                if proj.in_front:
                    pts.append((int(round(proj.u_px)), int(round(proj.v_px))))
            if len(pts) >= 2:
                cv2.polylines(frame, [np.array(pts, dtype=np.int32).reshape((-1, 1, 2))], False, grid_color, 1, cv2.LINE_AA)

        for el in np.arange(max(-80.0, el_lo), min(80.0, el_hi) + 0.1, grid_step):
            pts = []
            for az in np.linspace(az_lo, az_hi, 10):
                proj = camera.project(spherical_to_world(float(az), float(el), 500.0), use_effective_pose=True)
                if proj.in_front:
                    pts.append((int(round(proj.u_px)), int(round(proj.v_px))))
            if len(pts) >= 2:
                cv2.polylines(frame, [np.array(pts, dtype=np.int32).reshape((-1, 1, 2))], False, grid_color, 1, cv2.LINE_AA)

        # Tiny subtle coordinate tick at world center (0, 0)
        c_proj = camera.project(spherical_to_world(0.0, 0.0, 500.0), use_effective_pose=True)
        if c_proj.in_fov:
            cu, cv = int(round(c_proj.u_px)), int(round(c_proj.v_px))
            cv2.drawMarker(frame, (cu, cv), (55, 50, 38), cv2.MARKER_CROSS, 10, 1)

    def _draw_stars(self, frame: np.ndarray, camera: VirtualCamera) -> None:
        h, w = frame.shape[:2]
        if self._star_xyz.shape[0] == 0:
            return
        # Vectorized projection for high FPS even at 1280x720
        from .coordinate_system import camera_basis_matrix, focal_lengths_px

        R = camera_basis_matrix(camera.effective_pan_deg, camera.effective_tilt_deg)
        cam_pts = self._star_xyz @ R.T
        in_front = cam_pts[:, 2] > 1.0
        if not np.any(in_front):
            return
        fx, fy = focal_lengths_px(w, h, camera.hfov_deg, camera.vfov_deg)
        cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
        cp = cam_pts[in_front]
        us = cx + fx * (cp[:, 0] / cp[:, 2])
        vs = cy - fy * (cp[:, 1] / cp[:, 2])
        in_bounds = (us >= 0) & (us < w) & (vs >= 0) & (vs < h)
        if not np.any(in_bounds):
            return
        us = us[in_bounds]
        vs = vs[in_bounds]
        bright = self._star_brightness[in_front][in_bounds]
        radii = self._star_radius[in_front][in_bounds]
        tints = self._star_tint[in_front][in_bounds]

        for u, v, br, r, tint in zip(us, vs, bright, radii, tints):
            col = (
                int(min(220, br * tint[0])),
                int(min(220, br * tint[1])),
                int(min(220, br * tint[2])),
            )
            iu, iv = int(round(u)), int(round(v))
            if not (0 <= iu < w and 0 <= iv < h):
                continue
            if r <= 1:
                frame[iv, iu] = np.maximum(frame[iv, iu], col)
            else:
                cv2.circle(frame, (iu, iv), int(r), col, -1, cv2.LINE_AA)

    def _draw_beacon(
        self,
        frame: np.ndarray,
        u: float,
        v: float,
        app_radius_px: float,
        bgr_color: Tuple[int, int, int],
        intensity: float,
    ) -> None:
        """Draw a physically styled Gaussian optical beacon spot with halo and saturated core."""
        h, w = frame.shape[:2]
        core_r = float(np.clip(app_radius_px, 4.5, 22.0))
        halo_r = core_r * 3.4
        pad = int(math.ceil(halo_r + 3))
        ix, iy = int(round(u)), int(round(v))

        x0 = max(0, ix - pad)
        y0 = max(0, iy - pad)
        x1 = min(w, ix + pad + 1)
        y1 = min(h, iy + pad + 1)
        if x1 <= x0 or y1 <= y0:
            return

        xs = np.arange(x0, x1, dtype=np.float32) - np.float32(u)
        ys = np.arange(y0, y1, dtype=np.float32) - np.float32(v)
        dx, dy = np.meshgrid(xs, ys)
        r2 = dx * dx + dy * dy

        # Outer saturated halo (great for HSV color detection even at low intensity)
        halo = np.exp(-r2 / (2.0 * (core_r * 1.15) ** 2)) * min(1.0, intensity * 0.92)
        # Inner bright core (gives realistic optical laser beacon bloom)
        core = np.exp(-r2 / (2.0 * (core_r * 0.52) ** 2)) * min(1.0, intensity * 0.85)

        patch = frame[y0:y1, x0:x1].astype(np.float32)
        color_vec = np.array(bgr_color, dtype=np.float32)
        white_vec = np.array([255.0, 255.0, 255.0], dtype=np.float32)

        added = halo[:, :, None] * color_vec[None, None, :] + core[:, :, None] * (0.45 * white_vec + 0.55 * color_vec)[None, None, :]
        frame[y0:y1, x0:x1] = np.clip(patch + added, 0.0, 255.0).astype(np.uint8)
