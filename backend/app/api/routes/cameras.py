"""
Camera management API routes
"""
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from typing import List, Optional
import logging

from ...core.camera_manager import CameraManager, create_camera_source, CameraStatus
from ...core.video_capture import CameraProtocol

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/cameras", tags=["cameras"])

# Global camera manager instance
camera_manager = CameraManager(max_cameras=8)


class CameraCreate(BaseModel):
    """Request model for creating a camera"""
    id: str
    name: str
    source: str
    protocol: str = "usb"
    width: int = 1920
    height: int = 1080
    fps: int = 30


class CameraResponse(BaseModel):
    """Response model for camera info"""
    id: str
    name: str
    is_running: bool
    frame_count: int
    fps: float
    width: int
    height: int
    protocol: str


class CameraListResponse(BaseModel):
    """Response model for camera list"""
    cameras: List[CameraResponse]
    total: int


class DetectedCamera(BaseModel):
    """Detected USB camera info"""
    index: int
    width: float
    height: float
    fps: float
    backend: str


@router.get("/", response_model=CameraListResponse)
async def list_cameras():
    """List all configured cameras"""
    statuses = camera_manager.get_all_status()
    
    cameras = [
        CameraResponse(
            id=s.id,
            name=s.name,
            is_running=s.is_running,
            frame_count=s.frame_count,
            fps=s.fps,
            width=s.width,
            height=s.height,
            protocol=s.protocol
        )
        for s in statuses
    ]
    
    return CameraListResponse(cameras=cameras, total=len(cameras))


@router.post("/", status_code=status.HTTP_201_CREATED)
async def add_camera(camera: CameraCreate):
    """Add a new camera source"""
    source = create_camera_source(
        camera_id=camera.id,
        name=camera.name,
        source=camera.source,
        protocol=camera.protocol,
        width=camera.width,
        height=camera.height,
        fps=camera.fps
    )
    
    success = camera_manager.add_camera(source)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to add camera. Check if ID already exists or max cameras reached."
        )
    
    return {"message": f"Camera {camera.id} added successfully"}


@router.delete("/{camera_id}")
async def remove_camera(camera_id: str):
    """Remove a camera source"""
    success = camera_manager.remove_camera(camera_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera {camera_id} not found"
        )
    
    return {"message": f"Camera {camera_id} removed"}


@router.post("/{camera_id}/start")
async def start_camera(camera_id: str):
    """Start capturing from a camera"""
    success = await camera_manager.start_camera(camera_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to start camera {camera_id}"
        )
    
    return {"message": f"Camera {camera_id} started"}


@router.post("/{camera_id}/stop")
async def stop_camera(camera_id: str):
    """Stop capturing from a camera"""
    success = await camera_manager.stop_camera(camera_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera {camera_id} not found"
        )
    
    return {"message": f"Camera {camera_id} stopped"}


@router.post("/start-all")
async def start_all_cameras():
    """Start all cameras"""
    results = await camera_manager.start_all()
    
    return {
        "message": "Started cameras",
        "results": results
    }


@router.post("/stop-all")
async def stop_all_cameras():
    """Stop all cameras"""
    await camera_manager.stop_all()
    return {"message": "All cameras stopped"}


@router.get("/{camera_id}/status", response_model=CameraResponse)
async def get_camera_status(camera_id: str):
    """Get status of a specific camera"""
    status = camera_manager.get_camera_status(camera_id)
    
    if not status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera {camera_id} not found"
        )
    
    return CameraResponse(
        id=status.id,
        name=status.name,
        is_running=status.is_running,
        frame_count=status.frame_count,
        fps=status.fps,
        width=status.width,
        height=status.height,
        protocol=status.protocol
    )


@router.get("/detect/usb", response_model=List[DetectedCamera])
async def detect_usb_cameras():
    """Detect available USB cameras"""
    cameras = CameraManager.detect_usb_cameras()
    
    return [
        DetectedCamera(
            index=cam["index"],
            width=cam["width"],
            height=cam["height"],
            fps=cam["fps"],
            backend=cam["backend"]
        )
        for cam in cameras
    ]

