"""
Frame synchronization module for multi-camera capture
"""
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from collections import deque
import threading
import time
import logging

from .video_capture import Frame

logger = logging.getLogger(__name__)


@dataclass
class SyncedFrameSet:
    """A set of frames synchronized across multiple cameras"""
    timestamp: float  # Reference timestamp
    frames: Dict[str, Frame]  # camera_id -> Frame
    camera_ids: List[str]
    sync_quality: float  # 0.0 - 1.0, how well synced
    
    @property
    def num_cameras(self) -> int:
        return len(self.frames)
    
    def get_frame(self, camera_id: str) -> Optional[Frame]:
        return self.frames.get(camera_id)
    
    def has_all_cameras(self, camera_ids: List[str]) -> bool:
        return all(cid in self.frames for cid in camera_ids)


class FrameSynchronizer:
    """
    Synchronizes frames from multiple cameras based on timestamps.
    Uses a sliding window approach to match frames across cameras.
    """
    
    def __init__(
        self,
        camera_ids: List[str],
        tolerance_ms: float = 33.3,  # ~1 frame at 30fps
        buffer_size: int = 30,
        min_cameras: int = 2
    ):
        self.camera_ids = camera_ids
        self.tolerance_s = tolerance_ms / 1000.0
        self.buffer_size = buffer_size
        self.min_cameras = min_cameras
        
        # Frame buffers for each camera
        self._buffers: Dict[str, deque] = {
            cid: deque(maxlen=buffer_size) for cid in camera_ids
        }
        
        # Synchronized frame output queue
        self._synced_queue: deque = deque(maxlen=buffer_size)
        
        self._lock = threading.Lock()
        self._last_sync_time = 0.0
        
    def add_frame(self, frame: Frame) -> Optional[SyncedFrameSet]:
        """
        Add a frame from a camera and attempt synchronization.
        Returns a SyncedFrameSet if synchronization succeeded.
        """
        if frame.camera_id not in self.camera_ids:
            logger.warning(f"Unknown camera: {frame.camera_id}")
            return None
        
        with self._lock:
            self._buffers[frame.camera_id].append(frame)
            return self._try_synchronize(frame.timestamp)
    
    def _try_synchronize(self, reference_time: float) -> Optional[SyncedFrameSet]:
        """Try to create a synchronized frame set"""
        matched_frames: Dict[str, Frame] = {}
        timestamps: List[float] = []
        
        for camera_id in self.camera_ids:
            buffer = self._buffers[camera_id]
            if not buffer:
                continue
            
            # Find the frame closest to reference time
            best_frame = None
            best_diff = float('inf')
            
            for frame in buffer:
                diff = abs(frame.timestamp - reference_time)
                if diff < best_diff:
                    best_diff = diff
                    best_frame = frame
            
            # Check if within tolerance
            if best_frame and best_diff <= self.tolerance_s:
                matched_frames[camera_id] = best_frame
                timestamps.append(best_frame.timestamp)
        
        # Check if we have enough cameras
        if len(matched_frames) < self.min_cameras:
            return None
        
        # Calculate sync quality (1.0 = perfect sync)
        if len(timestamps) > 1:
            max_diff = max(timestamps) - min(timestamps)
            sync_quality = max(0.0, 1.0 - (max_diff / self.tolerance_s))
        else:
            sync_quality = 1.0
        
        # Create synced frame set
        avg_timestamp = np.mean(timestamps)
        synced_set = SyncedFrameSet(
            timestamp=avg_timestamp,
            frames=matched_frames,
            camera_ids=list(matched_frames.keys()),
            sync_quality=sync_quality
        )
        
        self._synced_queue.append(synced_set)
        self._last_sync_time = reference_time
        
        # Clean up old frames from buffers
        self._cleanup_buffers(avg_timestamp)
        
        return synced_set
    
    def _cleanup_buffers(self, reference_time: float):
        """Remove old frames from buffers"""
        cutoff_time = reference_time - (self.tolerance_s * 2)
        
        for camera_id in self.camera_ids:
            buffer = self._buffers[camera_id]
            while buffer and buffer[0].timestamp < cutoff_time:
                buffer.popleft()
    
    def get_latest_synced(self) -> Optional[SyncedFrameSet]:
        """Get the most recent synchronized frame set"""
        with self._lock:
            if self._synced_queue:
                return self._synced_queue[-1]
            return None
    
    def get_synced_frames(self, count: int = 1) -> List[SyncedFrameSet]:
        """Get the N most recent synchronized frame sets"""
        with self._lock:
            return list(self._synced_queue)[-count:]
    
    def update_cameras(self, camera_ids: List[str]):
        """Update the list of cameras to synchronize"""
        with self._lock:
            # Add new cameras
            for cid in camera_ids:
                if cid not in self._buffers:
                    self._buffers[cid] = deque(maxlen=self.buffer_size)
            
            # Remove old cameras
            for cid in list(self._buffers.keys()):
                if cid not in camera_ids:
                    del self._buffers[cid]
            
            self.camera_ids = camera_ids
    
    def get_buffer_status(self) -> Dict[str, int]:
        """Get the number of frames in each camera's buffer"""
        with self._lock:
            return {cid: len(buf) for cid, buf in self._buffers.items()}
    
    def clear(self):
        """Clear all buffers"""
        with self._lock:
            for buffer in self._buffers.values():
                buffer.clear()
            self._synced_queue.clear()


class HardwareSyncAdapter:
    """
    Adapter for hardware-synced cameras (e.g., genlock, trigger cables).
    Assumes frames arrive already synchronized.
    """
    
    def __init__(self, camera_ids: List[str]):
        self.camera_ids = camera_ids
        self._current_set: Dict[str, Frame] = {}
        self._frame_number = 0
        self._lock = threading.Lock()
    
    def add_frame(self, frame: Frame) -> Optional[SyncedFrameSet]:
        """Add a frame and return synced set when all cameras captured"""
        with self._lock:
            self._current_set[frame.camera_id] = frame
            
            # Check if we have frames from all cameras
            if set(self._current_set.keys()) == set(self.camera_ids):
                synced = SyncedFrameSet(
                    timestamp=frame.timestamp,
                    frames=self._current_set.copy(),
                    camera_ids=self.camera_ids.copy(),
                    sync_quality=1.0  # Hardware sync is perfect
                )
                self._current_set.clear()
                self._frame_number += 1
                return synced
            
            return None

