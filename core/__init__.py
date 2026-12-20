"""Core package for ORBITRACK AI simulation environment."""
from .coordinate_system import (
    ProjectionResult,
    angular_separation_deg,
    camera_basis_matrix,
    camera_forward_vector,
    camera_to_image_plane,
    camera_to_world,
    focal_lengths_px,
    image_plane_to_pixel,
    pixel_radius_for_object,
    pixel_to_angular_offset,
    project_world_point,
    spherical_to_world,
    world_to_camera,
    world_to_spherical,
)
from .scene_renderer import SceneRenderer
from .target_generator import COLOR_BGR_MAP, BeaconTarget, TargetGenerator
from .virtual_camera import VirtualCamera

__all__ = [
    "BeaconTarget",
    "COLOR_BGR_MAP",
    "ProjectionResult",
    "SceneRenderer",
    "TargetGenerator",
    "VirtualCamera",
    "angular_separation_deg",
    "camera_basis_matrix",
    "camera_forward_vector",
    "camera_to_image_plane",
    "camera_to_world",
    "focal_lengths_px",
    "image_plane_to_pixel",
    "pixel_radius_for_object",
    "pixel_to_angular_offset",
    "project_world_point",
    "spherical_to_world",
    "world_to_camera",
    "world_to_spherical",
]
