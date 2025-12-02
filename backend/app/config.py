"""
Configuration settings for the MoCap system
"""
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List, Optional
from pathlib import Path


class CameraConfig(BaseSettings):
    """Configuration for a single camera"""
    id: str
    name: str
    source: str  # USB index, RTSP URL, or HTTP URL
    protocol: str = "usb"  # usb, rtsp, http
    width: int = 1920
    height: int = 1080
    fps: int = 30
    enabled: bool = True


class DetectionConfig(BaseSettings):
    """Detection module configuration"""
    model: str = "yolov8n.pt"  # YOLO model
    confidence_threshold: float = 0.5
    nms_threshold: float = 0.4
    device: str = "cuda"  # cuda or cpu
    
    # Pose estimation
    pose_model: str = "mediapipe"  # mediapipe or hrnet
    pose_complexity: int = 1  # 0, 1, or 2 for MediaPipe
    
    # Tracking
    tracker: str = "bytetrack"  # bytetrack or deepsort
    track_buffer: int = 30
    match_threshold: float = 0.8


class ReconstructionConfig(BaseSettings):
    """3D reconstruction configuration"""
    min_cameras: int = 2  # Minimum cameras for triangulation
    reprojection_threshold: float = 10.0  # pixels
    smoothing_window: int = 5  # frames
    skeleton_type: str = "body25"  # body25, coco, or custom


class ExportConfig(BaseSettings):
    """Export configuration"""
    output_dir: Path = Path("exports")
    default_format: str = "bvh"
    fbx_version: str = "FBX202000"
    fps: int = 30


class Settings(BaseSettings):
    """Main application settings"""
    app_name: str = "IMCT MoCap"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 8000
    
    # Paths
    data_dir: Path = Path("data")
    calibration_dir: Path = Path("calibration")
    models_dir: Path = Path("models")
    
    # Camera settings
    max_cameras: int = 8
    sync_tolerance_ms: float = 33.3  # ~30fps sync tolerance
    
    # Processing
    detection: DetectionConfig = Field(default_factory=DetectionConfig)
    reconstruction: ReconstructionConfig = Field(default_factory=ReconstructionConfig)
    export: ExportConfig = Field(default_factory=ExportConfig)
    
    # WebSocket
    ws_frame_rate: int = 30  # Target frame rate for streaming
    
    class Config:
        env_file = ".env"
        env_prefix = "MOCAP_"


settings = Settings()

