"""Target localization and data association from CV detection candidates."""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

from .beacon_detector import DetectionCandidate


class TargetLocalizer:
    """Selects the primary optical beacon measurement using confidence and spatial gating."""

    def __init__(self, association_gate_px: float = 180.0):
        self.association_gate_px = float(max(20.0, association_gate_px))

    def configure(self, association_gate_px: float) -> None:
        self.association_gate_px = float(max(20.0, association_gate_px))

    def select_measurement(
        self,
        candidates: List[DetectionCandidate],
        predicted_xy: Optional[Tuple[float, float]] = None,
        use_gate: bool = False,
        frame_center: Optional[Tuple[float, float]] = None,
    ) -> Optional[DetectionCandidate]:
        """Choose the most likely beacon candidate matching the tracked target.

        If `use_gate` is True and `predicted_xy` is supplied, prefer candidates within the
        Kalman innovation gate to reject false detections / bright clutter.
        """
        if not candidates:
            return None

        if use_gate and predicted_xy is not None:
            px, py = predicted_xy
            gated = []
            for cand in candidates:
                dist = math.hypot(cand.x_px - px, cand.y_px - py)
                if dist <= self.association_gate_px:
                    # Composite score: high confidence + proximity to predicted state
                    prox_score = 1.0 - (dist / self.association_gate_px)
                    score = 0.55 * cand.confidence + 0.45 * prox_score
                    gated.append((score, cand))
            if gated:
                gated.sort(key=lambda pair: pair[0], reverse=True)
                return gated[0][1]
            # Strict gating rejected all outliers (false detections far from track)
            return None

        # Initial acquisition / reacquisition: highest confidence, gently favoring center
        if frame_center is not None and len(candidates) > 1:
            cx, cy = frame_center
            max_r = max(1.0, math.hypot(cx, cy))
            scored = []
            for cand in candidates:
                dist_norm = math.hypot(cand.x_px - cx, cand.y_px - cy) / max_r
                score = 0.80 * cand.confidence + 0.20 * (1.0 - min(1.0, dist_norm))
                scored.append((score, cand))
            scored.sort(key=lambda pair: pair[0], reverse=True)
            return scored[0][1]

        return candidates[0]
