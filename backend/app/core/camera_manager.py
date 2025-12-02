"""
Camera manager for handling multiple camera sources
"""
import asyncio
import logging
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
import cv2

from .video_capture import VideoCapture, AsyncVideoCapture, CameraSource, Frame, CameraProtocol

logger = logging.getLogger(__name__)


@dataclass
class CameraStatus:
    """Status information for a camera"""
    id: str
    name: str
    is_running: bool
    frame_count: int
    fps: float
    width: int
    height: int
    protocol: str
    last_error: Optional[str] = None


class CameraManager:
    """
    Manages multiple camera sources with unified interface.
    Supports adding, removing, and monitoring cameras.
    """
    
    def __init__(self, max_cameras: int = 8):
        self.max_cameras = max_cameras
        self._cameras: Dict[str, AsyncVideoCapture] = {}
        self._sources: Dict[str, CameraSource] = {}
        self._frame_callbacks: List[Callable[[str, Frame], None]] = []
        self._fps_counters: Dict[str, list] = {}
        
    def add_camera(self, source: CameraSource) -> bool:
        """Add a new camera source"""
        if len(self._cameras) >= self.max_cameras:
            logger.error(f"Maximum cameras ({self.max_cameras}) reached")
            return False
            
        if source.id in self._cameras:
            logger.warning(f"Camera {source.id} already exists")
            return False
        
        capture = AsyncVideoCapture(source)
        self._cameras[source.id] = capture
        self._sources[source.id] = source
        self._fps_counters[source.id] = []
        
        logger.info(f"Added camera {source.id}: {source.name}")
        return True
    
    def remove_camera(self, camera_id: str) -> bool:
        """Remove a camera source"""
        if camera_id not in self._cameras:
            logger.warning(f"Camera {camera_id} not found")
            return False
        
        capture = self._cameras[camera_id]
        if capture.is_running:
            asyncio.create_task(capture.stop())
        
        del self._cameras[camera_id]
        del self._sources[camera_id]
        del self._fps_counters[camera_id]
        
        logger.info(f"Removed camera {camera_id}")
        return True
    
    async def start_camera(self, camera_id: str) -> bool:
        """Start a specific camera"""
        if camera_id not in self._cameras:
            logger.error(f"Camera {camera_id} not found")
            return False
        
        return await self._cameras[camera_id].start()
    
    async def stop_camera(self, camera_id: str) -> bool:
        """Stop a specific camera"""
        if camera_id not in self._cameras:
            logger.error(f"Camera {camera_id} not found")
            return False
        
        await self._cameras[camera_id].stop()
        return True
    
    async def start_all(self) -> Dict[str, bool]:
        """Start all cameras"""
        results = {}
        tasks = []
        
        for camera_id in self._cameras:
            task = asyncio.create_task(self.start_camera(camera_id))
            tasks.append((camera_id, task))
        
        for camera_id, task in tasks:
            results[camera_id] = await task
        
        return results
    
    async def stop_all(self):
        """Stop all cameras"""
        tasks = [self.stop_camera(cid) for cid in self._cameras]
        await asyncio.gather(*tasks)
    
    def get_frame(self, camera_id: str) -> Optional[Frame]:
        """Get latest frame from a specific camera"""
        if camera_id not in self._cameras:
            return None
        return self._cameras[camera_id].get_latest_frame()
    
    def get_all_frames(self) -> Dict[str, Optional[Frame]]:
        """Get latest frames from all cameras"""
        return {cid: self.get_frame(cid) for cid in self._cameras}
    
    def get_camera_status(self, camera_id: str) -> Optional[CameraStatus]:
        """Get status of a specific camera"""
        if camera_id not in self._cameras:
            return None
        
        capture = self._cameras[camera_id]
        source = self._sources[camera_id]
        
        # Calculate FPS from recent frames
        fps_list = self._fps_counters.get(camera_id, [])
        fps = len(fps_list) / 1.0 if fps_list else 0.0
        
        return CameraStatus(
            id=source.id,
            name=source.name,
            is_running=capture.is_running,
            frame_count=capture._capture.frame_count if capture._capture else 0,
            fps=fps,
            width=source.width,
            height=source.height,
            protocol=source.protocol.value
        )
    
    def get_all_status(self) -> List[CameraStatus]:
        """Get status of all cameras"""
        return [
            status for cid in self._cameras 
            if (status := self.get_camera_status(cid)) is not None
        ]
    
    def list_cameras(self) -> List[str]:
        """List all camera IDs"""
        return list(self._cameras.keys())
    
    @staticmethod
    def detect_usb_cameras() -> List[Dict]:
        """Detect available USB cameras"""
        available = []
        
        for i in range(10):  # Check first 10 indices
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
            if cap.isOpened():
                width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
                height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
                fps = cap.get(cv2.CAP_PROP_FPS)
                backend = cap.getBackendName()
                
                available.append({
                    "index": i,
                    "width": width,
                    "height": height,
                    "fps": fps,
                    "backend": backend
                })
                cap.release()
        
        return available
    
    def register_frame_callback(self, callback: Callable[[str, Frame], None]):
        """Register a callback for frames from any camera"""
        self._frame_callbacks.append(callback)
        
        # Register with all existing cameras
        for camera_id, capture in self._cameras.items():
            capture._capture._capture.register_callback(
                lambda f, cid=camera_id: self._dispatch_callback(cid, f)
            )
    
    def _dispatch_callback(self, camera_id: str, frame: Frame):
        """Dispatch frame to all registered callbacks"""
        for callback in self._frame_callbacks:
            try:
                callback(camera_id, frame)
            except Exception as e:
                logger.error(f"Frame callback error: {e}")


def create_camera_source(
    camera_id: str,
    name: str,
    source: str,
    protocol: str = "usb",
    width: int = 1920,
    height: int = 1080,
    fps: int = 30
) -> CameraSource:
    """Helper function to create a camera source configuration"""
    return CameraSource(
        id=camera_id,
        name=name,
        source=source,
        protocol=CameraProtocol(protocol),
        width=width,
        height=height,
        fps=fps
    )

