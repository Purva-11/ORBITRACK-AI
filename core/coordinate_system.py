"""3D coordinate transformations, perspective projection, and angular geometry for ORBITRACK AI.

Coordinate convention (right-handed, zero roll):
- World frame:
    +X : East / Right
    +Y : Up
    +Z : Forward (nominal boresight when pan = 0 deg, tilt = 0 deg)
- Angles:
    az / pan   : rotation from +Z toward +X (degrees, positive right)
    el / tilt  : elevation above X-Z plane toward +Y (degrees, positive up)
- Camera frame (attached to pan-tilt gimbal):
    r (right)  : [ cos(pan), 0, -sin(pan) ]
    u (up)     : [ -sin(tilt)*sin(pan), cos(tilt), -sin(tilt)*cos(pan) ]
    f (forward): [ cos(tilt)*sin(pan), sin(tilt), cos(tilt)*cos(pan) ]
- Image frame:
    u_px increases right (0 .. width-1)
    v_px increases down  (0 .. height-1)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np


def wrap_angle_deg(angle: float) -> float:
    """Wrap angle to [-180, 180] degrees."""
    return (angle + 180.0) % 360.0 - 180.0


def spherical_to_world(az_deg: float, el_deg: float, distance_m: float) -> np.ndarray:
    """Convert spherical (azimuth, elevation, range) to 3D world coordinates (meters)."""
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    cos_el = math.cos(el)
    return np.array(
        [
            distance_m * cos_el * math.sin(az),
            distance_m * math.sin(el),
            distance_m * cos_el * math.cos(az),
        ],
        dtype=np.float64,
    )


def world_to_spherical(point_xyz: np.ndarray) -> Tuple[float, float, float]:
    """Convert 3D world coordinates to (azimuth_deg, elevation_deg, distance_m)."""
    x, y, z = float(point_xyz[0]), float(point_xyz[1]), float(point_xyz[2])
    dist = math.sqrt(x * x + y * y + z * z)
    if dist < 1e-12:
        return 0.0, 0.0, 0.0
    az = math.degrees(math.atan2(x, z))
    horiz = math.sqrt(x * x + z * z)
    el = math.degrees(math.atan2(y, horiz))
    return az, el, dist


def camera_basis_matrix(pan_deg: float, tilt_deg: float) -> np.ndarray:
    """Return 3x3 rotation matrix R whose rows are [right; up; forward] in world coords.

    So p_cam = R @ p_world.
    """
    p = math.radians(pan_deg)
    t = math.radians(tilt_deg)
    cp, sp = math.cos(p), math.sin(p)
    ct, st = math.cos(t), math.sin(t)
    return np.array(
        [
            [cp, 0.0, -sp],
            [-st * sp, ct, -st * cp],
            [ct * sp, st, ct * cp],
        ],
        dtype=np.float64,
    )


def camera_forward_vector(pan_deg: float, tilt_deg: float) -> np.ndarray:
    """Unit vector pointing along camera boresight in world coordinates."""
    return camera_basis_matrix(pan_deg, tilt_deg)[2]


def world_to_camera(point_xyz: np.ndarray, pan_deg: float, tilt_deg: float, origin_xyz: Optional[np.ndarray] = None) -> np.ndarray:
    """Transform a 3D world point into the camera coordinate frame."""
    p = np.asarray(point_xyz, dtype=np.float64)
    if origin_xyz is not None:
        p = p - np.asarray(origin_xyz, dtype=np.float64)
    R = camera_basis_matrix(pan_deg, tilt_deg)
    return R @ p


def camera_to_world(point_cam: np.ndarray, pan_deg: float, tilt_deg: float, origin_xyz: Optional[np.ndarray] = None) -> np.ndarray:
    """Transform a 3D camera-frame point back into world coordinates."""
    R = camera_basis_matrix(pan_deg, tilt_deg)
    p = R.T @ np.asarray(point_cam, dtype=np.float64)
    if origin_xyz is not None:
        p = p + np.asarray(origin_xyz, dtype=np.float64)
    return p


@dataclass(frozen=True)
class ProjectionResult:
    """Result of projecting a 3D point onto the virtual camera image plane."""

    x_cam: float
    y_cam: float
    z_cam: float
    x_norm: float
    y_norm: float
    u_px: float
    v_px: float
    in_front: bool
    in_fov: bool
    angular_offset_pan_deg: float
    angular_offset_tilt_deg: float
    total_angular_error_deg: float


def focal_lengths_px(width: int, height: int, hfov_deg: float, vfov_deg: float) -> Tuple[float, float]:
    """Compute pinhole camera focal lengths (fx, fy) in pixels from FOV."""
    fx = (width * 0.5) / math.tan(math.radians(hfov_deg * 0.5))
    fy = (height * 0.5) / math.tan(math.radians(vfov_deg * 0.5))
    return fx, fy


def camera_to_image_plane(point_cam: np.ndarray) -> Tuple[float, float, bool]:
    """Perspective division to normalized image plane coordinates (x_norm, y_norm, in_front)."""
    xc, yc, zc = float(point_cam[0]), float(point_cam[1]), float(point_cam[2])
    if zc <= 1e-6:
        return 0.0, 0.0, False
    return xc / zc, yc / zc, True


def image_plane_to_pixel(
    x_norm: float,
    y_norm: float,
    width: int,
    height: int,
    hfov_deg: float,
    vfov_deg: float,
) -> Tuple[float, float]:
    """Convert normalized image-plane coordinates to pixel coordinates (u, v)."""
    fx, fy = focal_lengths_px(width, height, hfov_deg, vfov_deg)
    cx = (width - 1) * 0.5
    cy = (height - 1) * 0.5
    u = cx + fx * x_norm
    v = cy - fy * y_norm
    return u, v


def pixel_to_angular_offset(
    u_px: float,
    v_px: float,
    width: int,
    height: int,
    hfov_deg: float,
    vfov_deg: float,
) -> Tuple[float, float]:
    """Convert pixel coordinates to (delta_pan_deg, delta_tilt_deg) relative to boresight."""
    fx, fy = focal_lengths_px(width, height, hfov_deg, vfov_deg)
    cx = (width - 1) * 0.5
    cy = (height - 1) * 0.5
    xn = (u_px - cx) / fx
    yn = (cy - v_px) / fy
    d_pan = math.degrees(math.atan(xn))
    d_tilt = math.degrees(math.atan2(yn, math.sqrt(1.0 + xn * xn)))
    return d_pan, d_tilt


def project_world_point(
    point_xyz: np.ndarray,
    pan_deg: float,
    tilt_deg: float,
    width: int,
    height: int,
    hfov_deg: float,
    vfov_deg: float,
    origin_xyz: Optional[np.ndarray] = None,
) -> ProjectionResult:
    """Full 3D world -> camera -> image plane -> pixel projection."""
    p_cam = world_to_camera(point_xyz, pan_deg, tilt_deg, origin_xyz)
    xc, yc, zc = float(p_cam[0]), float(p_cam[1]), float(p_cam[2])
    xn, yn, in_front = camera_to_image_plane(p_cam)

    if in_front:
        u_px, v_px = image_plane_to_pixel(xn, yn, width, height, hfov_deg, vfov_deg)
        in_fov = 0.0 <= u_px < width and 0.0 <= v_px < height
        d_pan = math.degrees(math.atan2(xc, zc))
        d_tilt = math.degrees(math.atan2(yc, math.sqrt(xc * xc + zc * zc)))
        total_err = math.degrees(math.acos(max(-1.0, min(1.0, zc / math.sqrt(xc * xc + yc * yc + zc * zc)))))
    else:
        u_px, v_px = -1.0, -1.0
        in_fov = False
        norm = math.sqrt(xc * xc + yc * yc + zc * zc)
        d_pan = math.degrees(math.atan2(xc, max(abs(zc), 1e-6))) * (1.0 if zc >= 0 else 1.0)
        d_tilt = math.degrees(math.atan2(yc, math.sqrt(xc * xc + zc * zc)))
        total_err = math.degrees(math.acos(max(-1.0, min(1.0, zc / norm)))) if norm > 1e-12 else 180.0

    return ProjectionResult(
        x_cam=xc,
        y_cam=yc,
        z_cam=zc,
        x_norm=xn,
        y_norm=yn,
        u_px=u_px,
        v_px=v_px,
        in_front=in_front,
        in_fov=in_fov,
        angular_offset_pan_deg=d_pan,
        angular_offset_tilt_deg=d_tilt,
        total_angular_error_deg=total_err,
    )


def angular_separation_deg(az1_deg: float, el1_deg: float, az2_deg: float, el2_deg: float) -> float:
    """Great-circle angular distance between two directions in degrees."""
    v1 = spherical_to_world(az1_deg, el1_deg, 1.0)
    v2 = spherical_to_world(az2_deg, el2_deg, 1.0)
    dot = float(np.clip(np.dot(v1, v2), -1.0, 1.0))
    return math.degrees(math.acos(dot))


def pixel_radius_for_object(radius_m: float, z_cam: float, width: int, hfov_deg: float) -> float:
    """Projected apparent radius in pixels for a spherical beacon."""
    if z_cam <= 1e-6:
        return 0.0
    fx = (width * 0.5) / math.tan(math.radians(hfov_deg * 0.5))
    return max(1.0, fx * (radius_m / z_cam))
