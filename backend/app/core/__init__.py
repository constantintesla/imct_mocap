"""
Core modules for video capture and camera management
"""
from .video_capture import VideoCapture, CameraSource
from .camera_manager import CameraManager
from .sync import FrameSynchronizer

__all__ = ["VideoCapture", "CameraSource", "CameraManager", "FrameSynchronizer"]

