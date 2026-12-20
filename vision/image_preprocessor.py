"""Image preprocessing pipeline for optical beacon detection."""

from __future__ import annotations

from typing import Any, Dict, Tuple

import cv2
import numpy as np


class ImagePreprocessor:
    """Applies noise reduction, adaptive brightness compensation, and BGR->HSV conversion."""

    def __init__(self, vision_cfg: Dict[str, Any]):
        self.gaussian_kernel: int = self._odd_kernel(int(vision_cfg.get("gaussian_kernel", 5)), minimum=1)
        self.adaptive_brightness: bool = bool(vision_cfg.get("adaptive_brightness", True))

    @staticmethod
    def _odd_kernel(k: int, minimum: int = 3) -> int:
        k = max(minimum, k)
        return k if k % 2 == 1 else k + 1

    def configure(self, vision_cfg: Dict[str, Any]) -> None:
        if "gaussian_kernel" in vision_cfg:
            self.gaussian_kernel = self._odd_kernel(int(vision_cfg["gaussian_kernel"]), minimum=1)
        if "adaptive_brightness" in vision_cfg:
            self.adaptive_brightness = bool(vision_cfg["adaptive_brightness"])

    def process(self, bgr_frame: np.ndarray) -> Tuple[np.ndarray, np.ndarray, float]:
        """Preprocess BGR frame for beacon detection.

        Returns:
            denoised_bgr: smoothed/adjusted BGR image
            hsv_frame: HSV representation
            mean_v: mean brightness (V channel) for adaptive thresholding
        """
        if self.gaussian_kernel >= 3:
            denoised = cv2.GaussianBlur(bgr_frame, (self.gaussian_kernel, self.gaussian_kernel), 0)
        else:
            denoised = bgr_frame

        hsv = cv2.cvtColor(denoised, cv2.COLOR_BGR2HSV)
        mean_v = float(np.mean(hsv[:, :, 2]))

        if self.adaptive_brightness:
            # Mildly boost contrast if frame is very dark (e.g. heavy dimming), or attenuate extreme global glare
            if mean_v > 140.0:
                scale = max(0.55, 110.0 / mean_v)
                v_adj = np.clip(hsv[:, :, 2].astype(np.float32) * scale, 0, 255).astype(np.uint8)
                hsv = hsv.copy()
                hsv[:, :, 2] = v_adj
                mean_v = float(np.mean(v_adj))

        return denoised, hsv, mean_v
