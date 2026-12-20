"""OpenCV-based optical beacon detection operating exclusively on rendered camera frames."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .image_preprocessor import ImagePreprocessor


DEFAULT_HSV_PROFILES: Dict[str, Dict[str, int]] = {
    "GREEN": {"h_low": 40, "h_high": 88, "s_low": 100, "s_high": 255, "v_low": 110, "v_high": 255},
    "CYAN": {"h_low": 80, "h_high": 105, "s_low": 100, "s_high": 255, "v_low": 110, "v_high": 255},
    "RED": {"h_low": 0, "h_high": 12, "s_low": 110, "s_high": 255, "v_low": 110, "v_high": 255, "h_low2": 168, "h_high2": 180},
    "AMBER": {"h_low": 15, "h_high": 38, "s_low": 110, "s_high": 255, "v_low": 110, "v_high": 255},
    "WHITE": {"h_low": 0, "h_high": 180, "s_low": 0, "s_high": 65, "v_low": 205, "v_high": 255},
}


@dataclass
class DetectionCandidate:
    """Single beacon candidate extracted purely from image processing."""

    x_px: float
    y_px: float
    radius_px: float
    bbox: Tuple[int, int, int, int]
    area_px: float
    circularity: float
    mean_intensity: float
    peak_intensity: float
    confidence: float
    label: str = "CAND"


@dataclass
class DetectionResult:
    """Complete output of running the CV pipeline on one frame."""

    candidates: List[DetectionCandidate] = field(default_factory=list)
    mask: Optional[np.ndarray] = None
    mean_brightness: float = 0.0
    threshold_v_used: int = 110


class BeaconDetector:
    """Detects optical beacons in camera frames using HSV segmentation, morphology, and contours."""

    def __init__(self, vision_cfg: Dict[str, Any]):
        self.preprocessor = ImagePreprocessor(vision_cfg)
        self.profiles: Dict[str, Dict[str, int]] = {k: dict(v) for k, v in DEFAULT_HSV_PROFILES.items()}
        for k, v in vision_cfg.get("hsv_profiles", {}).items():
            self.profiles[k.upper()] = dict(v)

        self.color_profile: str = str(vision_cfg.get("color_profile", "GREEN")).upper()
        self.custom_hsv: Optional[Dict[str, int]] = None
        self.morph_open_k: int = self._odd(int(vision_cfg.get("morph_open_kernel", 3)))
        self.morph_close_k: int = self._odd(int(vision_cfg.get("morph_close_kernel", 5)))
        self.min_area: float = float(vision_cfg.get("min_contour_area", 8.0))
        self.max_area: float = float(vision_cfg.get("max_contour_area", 18000.0))
        self.min_circularity: float = float(vision_cfg.get("min_circularity", 0.35))
        self.min_confidence: float = float(vision_cfg.get("min_confidence", 0.32))

    @staticmethod
    def _odd(k: int) -> int:
        k = max(1, k)
        return k if k % 2 == 1 else k + 1

    def configure(self, vision_cfg: Dict[str, Any]) -> None:
        self.preprocessor.configure(vision_cfg)
        if "color_profile" in vision_cfg:
            self.color_profile = str(vision_cfg["color_profile"]).upper()
            if self.color_profile in self.profiles:
                self.custom_hsv = None
        if "hsv_override" in vision_cfg and vision_cfg["hsv_override"]:
            self.custom_hsv = dict(vision_cfg["hsv_override"])
        if "morph_open_kernel" in vision_cfg:
            self.morph_open_k = self._odd(int(vision_cfg["morph_open_kernel"]))
        if "morph_close_kernel" in vision_cfg:
            self.morph_close_k = self._odd(int(vision_cfg["morph_close_kernel"]))
        if "min_contour_area" in vision_cfg:
            self.min_area = float(max(1.0, vision_cfg["min_contour_area"]))
        if "max_contour_area" in vision_cfg:
            self.max_area = float(max(self.min_area + 1.0, vision_cfg["max_contour_area"]))
        if "min_circularity" in vision_cfg:
            self.min_circularity = float(np.clip(vision_cfg["min_circularity"], 0.0, 1.0))
        if "min_confidence" in vision_cfg:
            self.min_confidence = float(np.clip(vision_cfg["min_confidence"], 0.0, 1.0))

    def get_active_hsv(self) -> Dict[str, int]:
        if self.custom_hsv is not None:
            return dict(self.custom_hsv)
        return dict(self.profiles.get(self.color_profile, self.profiles["GREEN"]))

    def set_custom_hsv(self, h_low: int, h_high: int, s_low: int, v_low: int) -> None:
        base = self.get_active_hsv()
        base.update(
            {
                "h_low": int(np.clip(h_low, 0, 180)),
                "h_high": int(np.clip(h_high, 0, 180)),
                "s_low": int(np.clip(s_low, 0, 255)),
                "v_low": int(np.clip(v_low, 0, 255)),
            }
        )
        self.custom_hsv = base

    def detect(self, bgr_frame: np.ndarray) -> DetectionResult:
        """Run full OpenCV detection pipeline on a rendered BGR camera frame."""
        denoised, hsv, mean_v = self.preprocessor.process(bgr_frame)
        hsv_bounds = self.get_active_hsv()

        # Adaptive V threshold reacts smoothly to scene brightness and noise floor
        v_low = int(hsv_bounds["v_low"])
        if self.preprocessor.adaptive_brightness:
            if mean_v > 35.0:
                v_low = int(np.clip(max(v_low, mean_v * 1.65), 80, 240))
            else:
                v_low = int(np.clip(v_low - 10, 65, 240))

        s_low = int(hsv_bounds["s_low"])
        s_high = int(hsv_bounds.get("s_high", 255))
        v_high = int(hsv_bounds.get("v_high", 255))

        lower1 = np.array([hsv_bounds["h_low"], s_low, v_low], dtype=np.uint8)
        upper1 = np.array([hsv_bounds["h_high"], s_high, v_high], dtype=np.uint8)
        mask = cv2.inRange(hsv, lower1, upper1)

        if "h_low2" in hsv_bounds and "h_high2" in hsv_bounds:
            lower2 = np.array([hsv_bounds["h_low2"], s_low, v_low], dtype=np.uint8)
            upper2 = np.array([hsv_bounds["h_high2"], s_high, v_high], dtype=np.uint8)
            mask = cv2.bitwise_or(mask, cv2.inRange(hsv, lower2, upper2))

        # Morphological opening removes isolated noise specks (stars / salt-and-pepper)
        if self.morph_open_k >= 3:
            k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (self.morph_open_k, self.morph_open_k))
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k_open)

        # Morphological closing bridges small turbulence gaps inside the beacon spot
        if self.morph_close_k >= 3:
            k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (self.morph_close_k, self.morph_close_k))
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k_close)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        v_channel = hsv[:, :, 2]

        candidates: List[DetectionCandidate] = []
        for cnt in contours:
            area = float(cv2.contourArea(cnt))
            if area < self.min_area or area > self.max_area:
                continue

            perimeter = float(cv2.arcLength(cnt, True))
            if perimeter < 1e-6:
                continue
            circularity = float(min(1.0, (4.0 * math.pi * area) / (perimeter * perimeter)))
            if circularity < self.min_circularity:
                continue

            x, y, w, h = cv2.boundingRect(cnt)
            roi_mask = mask[y : y + h, x : x + w]
            roi_v = v_channel[y : y + h, x : x + w]

            # Intensity-weighted centroid within contour ROI for sub-pixel precision
            weights = roi_v.astype(np.float64) * (roi_mask > 0).astype(np.float64)
            w_sum = float(np.sum(weights))
            if w_sum > 1e-6:
                yy, xx = np.mgrid[0:h, 0:w]
                cx = x + float(np.sum(xx * weights) / w_sum)
                cy = y + float(np.sum(yy * weights) / w_sum)
                active_vals = roi_v[roi_mask > 0]
                mean_int = float(np.mean(active_vals))
                peak_int = float(np.max(active_vals))
            else:
                m = cv2.moments(cnt)
                if m["m00"] < 1e-6:
                    continue
                cx = float(m["m10"] / m["m00"])
                cy = float(m["m01"] / m["m00"])
                mean_int = 0.0
                peak_int = 0.0

            (_, _), enc_r = cv2.minEnclosingCircle(cnt)
            # Confidence combines brightness, circularity, and area plausibility
            bright_score = min(1.0, (0.55 * peak_int + 0.45 * mean_int) / 245.0)
            circ_score = min(1.0, circularity / 0.85)
            # Optimal beacon area roughly 25..2500 px^2
            if area < 25.0:
                area_score = max(0.25, area / 25.0)
            elif area <= 3000.0:
                area_score = 1.0
            else:
                area_score = max(0.3, 1.0 - (area - 3000.0) / 15000.0)

            confidence = float(np.clip(0.42 * bright_score + 0.34 * circ_score + 0.24 * area_score, 0.0, 1.0))
            if confidence < self.min_confidence:
                continue

            candidates.append(
                DetectionCandidate(
                    x_px=cx,
                    y_px=cy,
                    radius_px=max(2.0, float(enc_r)),
                    bbox=(int(x), int(y), int(w), int(h)),
                    area_px=area,
                    circularity=circularity,
                    mean_intensity=mean_int,
                    peak_intensity=peak_int,
                    confidence=confidence,
                )
            )

        candidates.sort(key=lambda c: c.confidence, reverse=True)
        for i, cand in enumerate(candidates):
            cand.label = f"DET-{i + 1:02d}"

        return DetectionResult(
            candidates=candidates,
            mask=mask,
            mean_brightness=mean_v,
            threshold_v_used=v_low,
        )
