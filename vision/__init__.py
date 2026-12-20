"""Computer vision detection, localization, and Kalman tracking package."""
from .beacon_detector import BeaconDetector, DEFAULT_HSV_PROFILES, DetectionCandidate, DetectionResult
from .image_preprocessor import ImagePreprocessor
from .kalman_tracker import (
    STATE_ACQUIRING,
    STATE_LOST,
    STATE_PREDICTING,
    STATE_REACQUIRING,
    STATE_SEARCHING,
    STATE_TRACKING,
    KalmanTracker,
    TrackerSnapshot,
)
from .target_localizer import TargetLocalizer

__all__ = [
    "BeaconDetector",
    "DEFAULT_HSV_PROFILES",
    "DetectionCandidate",
    "DetectionResult",
    "ImagePreprocessor",
    "KalmanTracker",
    "STATE_ACQUIRING",
    "STATE_LOST",
    "STATE_PREDICTING",
    "STATE_REACQUIRING",
    "STATE_SEARCHING",
    "STATE_TRACKING",
    "TargetLocalizer",
    "TrackerSnapshot",
]
