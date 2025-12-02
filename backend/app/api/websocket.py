"""
WebSocket manager for real-time streaming
"""
import asyncio
import json
import base64
import cv2
import numpy as np
from typing import Dict, List, Set, Optional, Any
from dataclasses import dataclass, asdict
from fastapi import WebSocket, WebSocketDisconnect
import logging

logger = logging.getLogger(__name__)


@dataclass
class StreamFrame:
    """Frame data for WebSocket streaming"""
    camera_id: str
    frame_id: int
    timestamp: float
    image_base64: Optional[str] = None
    width: int = 0
    height: int = 0


@dataclass
class PoseData:
    """Pose data for WebSocket streaming"""
    person_id: int
    keypoints_2d: List[Dict]  # List of {x, y, confidence, name}
    keypoints_3d: Optional[List[Dict]] = None  # List of {x, y, z, confidence, name}
    bbox: Optional[List[float]] = None


@dataclass
class StreamMessage:
    """WebSocket message structure"""
    type: str  # frame, pose, skeleton, status, error
    data: Any
    timestamp: float


class WebSocketManager:
    """
    Manages WebSocket connections for real-time streaming.
    Supports multiple clients and different stream types.
    """
    
    def __init__(self):
        # Active connections by stream type
        self._connections: Dict[str, Set[WebSocket]] = {
            "video": set(),
            "pose_2d": set(),
            "pose_3d": set(),
            "skeleton": set(),
            "all": set()  # Receives everything
        }
        
        self._lock = asyncio.Lock()
        self._broadcast_tasks: List[asyncio.Task] = []
    
    async def connect(self, websocket: WebSocket, stream_type: str = "all"):
        """Accept a new WebSocket connection"""
        await websocket.accept()
        
        async with self._lock:
            if stream_type in self._connections:
                self._connections[stream_type].add(websocket)
            self._connections["all"].add(websocket)
        
        logger.info(f"WebSocket connected: {stream_type}")
        
        # Send initial status
        await self.send_personal(websocket, StreamMessage(
            type="status",
            data={"connected": True, "stream_type": stream_type},
            timestamp=asyncio.get_event_loop().time()
        ))
    
    async def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection"""
        async with self._lock:
            for connections in self._connections.values():
                connections.discard(websocket)
        
        logger.info("WebSocket disconnected")
    
    async def send_personal(self, websocket: WebSocket, message: StreamMessage):
        """Send message to a specific client"""
        try:
            await websocket.send_json(asdict(message))
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
            await self.disconnect(websocket)
    
    async def broadcast(self, stream_type: str, message: StreamMessage):
        """Broadcast message to all clients of a stream type"""
        async with self._lock:
            connections = self._connections.get(stream_type, set()).copy()
            all_connections = self._connections["all"].copy()
        
        targets = connections | all_connections
        
        if not targets:
            return
        
        message_dict = asdict(message)
        
        # Send to all connected clients
        disconnected = []
        
        for websocket in targets:
            try:
                await websocket.send_json(message_dict)
            except Exception:
                disconnected.append(websocket)
        
        # Clean up disconnected clients
        for websocket in disconnected:
            await self.disconnect(websocket)
    
    async def broadcast_frame(
        self,
        camera_id: str,
        frame_id: int,
        timestamp: float,
        image: np.ndarray,
        quality: int = 80,
        max_size: tuple = (640, 480)
    ):
        """Broadcast a video frame"""
        # Resize for streaming
        h, w = image.shape[:2]
        if w > max_size[0] or h > max_size[1]:
            scale = min(max_size[0] / w, max_size[1] / h)
            new_size = (int(w * scale), int(h * scale))
            image = cv2.resize(image, new_size)
        
        # Encode to JPEG
        _, buffer = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, quality])
        image_base64 = base64.b64encode(buffer).decode('utf-8')
        
        frame_data = StreamFrame(
            camera_id=camera_id,
            frame_id=frame_id,
            timestamp=timestamp,
            image_base64=image_base64,
            width=image.shape[1],
            height=image.shape[0]
        )
        
        message = StreamMessage(
            type="frame",
            data=asdict(frame_data),
            timestamp=timestamp
        )
        
        await self.broadcast("video", message)
    
    async def broadcast_pose_2d(
        self,
        camera_id: str,
        timestamp: float,
        poses: List[PoseData]
    ):
        """Broadcast 2D pose data"""
        message = StreamMessage(
            type="pose_2d",
            data={
                "camera_id": camera_id,
                "poses": [asdict(p) for p in poses]
            },
            timestamp=timestamp
        )
        
        await self.broadcast("pose_2d", message)
    
    async def broadcast_pose_3d(
        self,
        timestamp: float,
        poses: List[PoseData]
    ):
        """Broadcast 3D pose/skeleton data"""
        message = StreamMessage(
            type="pose_3d",
            data={
                "poses": [asdict(p) for p in poses]
            },
            timestamp=timestamp
        )
        
        await self.broadcast("pose_3d", message)
    
    async def broadcast_skeleton(
        self,
        timestamp: float,
        skeleton_data: Dict
    ):
        """Broadcast full skeleton data for 3D visualization"""
        message = StreamMessage(
            type="skeleton",
            data=skeleton_data,
            timestamp=timestamp
        )
        
        await self.broadcast("skeleton", message)
    
    async def broadcast_status(self, status: Dict):
        """Broadcast system status"""
        message = StreamMessage(
            type="status",
            data=status,
            timestamp=asyncio.get_event_loop().time()
        )
        
        await self.broadcast("all", message)
    
    async def broadcast_error(self, error: str):
        """Broadcast error message"""
        message = StreamMessage(
            type="error",
            data={"message": error},
            timestamp=asyncio.get_event_loop().time()
        )
        
        await self.broadcast("all", message)
    
    def get_connection_count(self, stream_type: str = "all") -> int:
        """Get number of connections for a stream type"""
        return len(self._connections.get(stream_type, set()))
    
    def get_all_connection_counts(self) -> Dict[str, int]:
        """Get connection counts for all stream types"""
        return {k: len(v) for k, v in self._connections.items()}


# Global WebSocket manager instance
ws_manager = WebSocketManager()

