"""
Video capture module supporting USB, RTSP, and HTTP protocols
"""
import cv2
import numpy as np
import asyncio
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Callable, Tuple
from queue import Queue
import logging

logger = logging.getLogger(__name__)


class CameraProtocol(Enum):
    USB = "usb"
    RTSP = "rtsp"
    HTTP = "http"


@dataclass
class CameraSource:
    """Camera source configuration"""
    id: str
    name: str
    source: str  # Device index for USB, URL for RTSP/HTTP
    protocol: CameraProtocol = CameraProtocol.USB
    width: int = 1920
    height: int = 1080
    fps: int = 30
    buffer_size: int = 2


@dataclass
class Frame:
    """Captured frame with metadata"""
    camera_id: str
    frame_id: int
    timestamp: float  # Unix timestamp in seconds
    image: np.ndarray
    width: int
    height: int
    
    @property
    def shape(self) -> Tuple[int, int, int]:
        return self.image.shape


class VideoCapture:
    """
    Async video capture from various sources.
    Supports USB cameras, RTSP streams, and HTTP streams.
    """
    
    def __init__(self, source: CameraSource):
        self.source = source
        self._capture: Optional[cv2.VideoCapture] = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._frame_queue: Queue = Queue(maxsize=source.buffer_size)
        self._frame_count = 0
        self._last_frame: Optional[Frame] = None
        self._callbacks: list[Callable[[Frame], None]] = []
        self._lock = threading.Lock()
        
    def _build_capture_string(self) -> str | int:
        """Build the capture source string based on protocol"""
        if self.source.protocol == CameraProtocol.USB:
            return int(self.source.source)
        elif self.source.protocol == CameraProtocol.RTSP:
            # RTSP URL with optional credentials
            return self.source.source
        elif self.source.protocol == CameraProtocol.HTTP:
            return self.source.source
        return self.source.source
    
    def _configure_capture(self) -> bool:
        """Configure capture device settings"""
        if self._capture is None:
            return False
            
        # Set resolution
        self._capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.source.width)
        self._capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.source.height)
        self._capture.set(cv2.CAP_PROP_FPS, self.source.fps)
        
        # Set buffer size (reduces latency)
        self._capture.set(cv2.CAP_PROP_BUFFERSIZE, self.source.buffer_size)
        
        # For RTSP, use TCP for more stable connection
        if self.source.protocol == CameraProtocol.RTSP:
            self._capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'H264'))
        
        # Verify settings
        actual_width = self._capture.get(cv2.CAP_PROP_FRAME_WIDTH)
        actual_height = self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
        actual_fps = self._capture.get(cv2.CAP_PROP_FPS)
        
        logger.info(
            f"Camera {self.source.id} configured: "
            f"{actual_width}x{actual_height} @ {actual_fps}fps"
        )
        
        return True
    
    def start(self) -> bool:
        """Start video capture in background thread"""
        if self._running:
            logger.warning(f"Camera {self.source.id} already running")
            return True
            
        capture_source = self._build_capture_string()
        
        # Use DirectShow backend on Windows for USB cameras
        if self.source.protocol == CameraProtocol.USB:
            self._capture = cv2.VideoCapture(capture_source, cv2.CAP_DSHOW)
        else:
            self._capture = cv2.VideoCapture(capture_source)
        
        if not self._capture.isOpened():
            logger.error(f"Failed to open camera {self.source.id}: {capture_source}")
            return False
        
        self._configure_capture()
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        
        logger.info(f"Camera {self.source.id} started")
        return True
    
    def stop(self):
        """Stop video capture"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        if self._capture:
            self._capture.release()
            self._capture = None
        logger.info(f"Camera {self.source.id} stopped")
    
    def _capture_loop(self):
        """Main capture loop running in background thread"""
        while self._running:
            if self._capture is None:
                break
                
            ret, image = self._capture.read()
            if not ret:
                logger.warning(f"Failed to read frame from camera {self.source.id}")
                time.sleep(0.01)
                continue
            
            timestamp = time.time()
            self._frame_count += 1
            
            frame = Frame(
                camera_id=self.source.id,
                frame_id=self._frame_count,
                timestamp=timestamp,
                image=image,
                width=image.shape[1],
                height=image.shape[0]
            )
            
            with self._lock:
                self._last_frame = frame
            
            # Add to queue (drop old frames if full)
            if self._frame_queue.full():
                try:
                    self._frame_queue.get_nowait()
                except:
                    pass
            self._frame_queue.put(frame)
            
            # Call registered callbacks
            for callback in self._callbacks:
                try:
                    callback(frame)
                except Exception as e:
                    logger.error(f"Callback error: {e}")
    
    def get_frame(self, timeout: float = 1.0) -> Optional[Frame]:
        """Get the next frame from the queue"""
        try:
            return self._frame_queue.get(timeout=timeout)
        except:
            return None
    
    def get_latest_frame(self) -> Optional[Frame]:
        """Get the most recent frame (non-blocking)"""
        with self._lock:
            return self._last_frame
    
    def register_callback(self, callback: Callable[[Frame], None]):
        """Register a callback for new frames"""
        self._callbacks.append(callback)
    
    def unregister_callback(self, callback: Callable[[Frame], None]):
        """Unregister a callback"""
        if callback in self._callbacks:
            self._callbacks.remove(callback)
    
    @property
    def is_running(self) -> bool:
        return self._running
    
    @property
    def frame_count(self) -> int:
        return self._frame_count
    
    def get_properties(self) -> dict:
        """Get current capture properties"""
        if self._capture is None:
            return {}
        return {
            "width": self._capture.get(cv2.CAP_PROP_FRAME_WIDTH),
            "height": self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT),
            "fps": self._capture.get(cv2.CAP_PROP_FPS),
            "backend": self._capture.getBackendName(),
        }


class AsyncVideoCapture:
    """
    Async wrapper for VideoCapture supporting asyncio
    """
    
    def __init__(self, source: CameraSource):
        self._capture = VideoCapture(source)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
    
    async def start(self) -> bool:
        """Start capture asynchronously"""
        self._loop = asyncio.get_event_loop()
        return await self._loop.run_in_executor(None, self._capture.start)
    
    async def stop(self):
        """Stop capture asynchronously"""
        if self._loop:
            await self._loop.run_in_executor(None, self._capture.stop)
    
    async def get_frame(self, timeout: float = 1.0) -> Optional[Frame]:
        """Get next frame asynchronously"""
        if self._loop:
            return await self._loop.run_in_executor(
                None, 
                lambda: self._capture.get_frame(timeout)
            )
        return None
    
    def get_latest_frame(self) -> Optional[Frame]:
        """Get latest frame (non-blocking)"""
        return self._capture.get_latest_frame()
    
    @property
    def is_running(self) -> bool:
        return self._capture.is_running

