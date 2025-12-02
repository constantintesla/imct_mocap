"""
Motion capture session API routes
"""
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import List, Optional, Dict
import asyncio
import time
import logging

from ...core.camera_manager import CameraManager
from ...core.sync import FrameSynchronizer
from ...detection.detector import PersonDetector
from ...detection.pose_estimator import PoseEstimator, MultiPersonPoseEstimator
from ...detection.tracker import ByteTracker
from ...reconstruction.triangulation import Triangulator
from ...reconstruction.pose_3d import Skeleton3D, convert_mediapipe_to_3d
from ..websocket import ws_manager, PoseData

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/capture", tags=["capture"])


class CaptureSession:
    """Manages a motion capture session"""
    
    def __init__(self):
        self.is_running = False
        self.is_recording = False
        self.frame_count = 0
        self.start_time: Optional[float] = None
        
        # Processing components
        self.detector: Optional[PersonDetector] = None
        self.pose_estimator: Optional[MultiPersonPoseEstimator] = None
        self.tracker: Optional[ByteTracker] = None
        self.triangulator: Optional[Triangulator] = None
        self.skeletons: Dict[int, Skeleton3D] = {}  # person_id -> Skeleton3D
        
        # Recording buffer
        self.recorded_poses: List = []
        
        self._task: Optional[asyncio.Task] = None
    
    def initialize(self, device: str = "cuda"):
        """Initialize ML models"""
        self.detector = PersonDetector(device=device)
        self.pose_estimator = MultiPersonPoseEstimator(
            detector=self.detector,
            pose_estimator=PoseEstimator()
        )
        self.tracker = ByteTracker()
        self.triangulator = Triangulator()
    
    async def start(self, camera_manager: CameraManager, frame_sync: FrameSynchronizer):
        """Start capture session"""
        if self.is_running:
            return
        
        self.is_running = True
        self.start_time = time.time()
        self.frame_count = 0
        
        # Start processing loop
        self._task = asyncio.create_task(
            self._process_loop(camera_manager, frame_sync)
        )
        
        logger.info("Capture session started")
    
    async def stop(self):
        """Stop capture session"""
        self.is_running = False
        
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        
        logger.info(f"Capture session stopped. Processed {self.frame_count} frames")
    
    def start_recording(self):
        """Start recording poses"""
        self.is_recording = True
        self.recorded_poses.clear()
        logger.info("Recording started")
    
    def stop_recording(self) -> List:
        """Stop recording and return recorded poses"""
        self.is_recording = False
        poses = self.recorded_poses.copy()
        logger.info(f"Recording stopped. Captured {len(poses)} poses")
        return poses
    
    async def _process_loop(
        self, 
        camera_manager: CameraManager,
        frame_sync: FrameSynchronizer
    ):
        """Main processing loop"""
        while self.is_running:
            try:
                # Get synchronized frames
                synced = frame_sync.get_latest_synced()
                
                if synced is None:
                    await asyncio.sleep(0.01)
                    continue
                
                self.frame_count += 1
                timestamp = synced.timestamp
                
                # Process each camera view
                all_poses_2d = {}
                
                for camera_id, frame in synced.frames.items():
                    # Detect poses
                    poses = self.pose_estimator.estimate(frame.image)
                    
                    # Update tracker
                    detections = self.detector.detect(frame.image)
                    tracked = self.tracker.update(detections)
                    
                    # Associate poses with tracks
                    for pose in poses:
                        # Store 2D keypoints for this camera
                        keypoints = {
                            i: kp.to_pixel(frame.width, frame.height)
                            for i, kp in enumerate(pose.keypoints)
                            if kp.is_visible
                        }
                        
                        if pose.person_id not in all_poses_2d:
                            all_poses_2d[pose.person_id] = {}
                        all_poses_2d[pose.person_id][camera_id] = keypoints
                    
                    # Broadcast 2D poses for this camera
                    pose_data = [
                        PoseData(
                            person_id=p.person_id or 0,
                            keypoints_2d=[
                                {
                                    "x": kp.x,
                                    "y": kp.y,
                                    "confidence": kp.visibility,
                                    "name": kp.name
                                }
                                for kp in p.keypoints
                            ],
                            bbox=list(p.bbox) if p.bbox else None
                        )
                        for p in poses
                    ]
                    
                    await ws_manager.broadcast_pose_2d(camera_id, timestamp, pose_data)
                    
                    # Broadcast video frame
                    await ws_manager.broadcast_frame(
                        camera_id, 
                        frame.frame_id,
                        timestamp,
                        frame.image
                    )
                
                # Triangulate 3D poses
                poses_3d = []
                
                for person_id, camera_keypoints in all_poses_2d.items():
                    if len(camera_keypoints) >= 2:
                        # Triangulate
                        triangulated = self.triangulator.triangulate_skeleton(
                            camera_keypoints
                        )
                        
                        if triangulated:
                            # Convert to Pose3D
                            pose_3d = convert_mediapipe_to_3d(
                                triangulated, 
                                timestamp,
                                person_id
                            )
                            
                            # Apply skeleton smoothing
                            if person_id not in self.skeletons:
                                self.skeletons[person_id] = Skeleton3D(person_id)
                            
                            smoothed = self.skeletons[person_id].update(pose_3d)
                            poses_3d.append(smoothed)
                            
                            # Record if recording
                            if self.is_recording:
                                self.recorded_poses.append(smoothed)
                
                # Broadcast 3D poses
                if poses_3d:
                    pose_data_3d = [
                        PoseData(
                            person_id=p.person_id,
                            keypoints_2d=[],
                            keypoints_3d=[
                                {
                                    "x": float(j.x),
                                    "y": float(j.y),
                                    "z": float(j.z),
                                    "confidence": j.confidence,
                                    "name": jt.name
                                }
                                for jt, j in p.joints.items()
                            ]
                        )
                        for p in poses_3d
                    ]
                    
                    await ws_manager.broadcast_pose_3d(timestamp, pose_data_3d)
                
                # Control frame rate
                await asyncio.sleep(1.0 / 30)  # Target 30fps
                
            except Exception as e:
                logger.error(f"Processing error: {e}")
                await asyncio.sleep(0.1)


# Global capture session
capture_session = CaptureSession()


class SessionConfig(BaseModel):
    """Configuration for capture session"""
    device: str = "cuda"


class SessionStatus(BaseModel):
    """Status of capture session"""
    is_running: bool
    is_recording: bool
    frame_count: int
    duration: float
    fps: float


@router.post("/initialize")
async def initialize_session(config: SessionConfig):
    """Initialize capture session with ML models"""
    try:
        capture_session.initialize(device=config.device)
        return {"message": "Session initialized", "device": config.device}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/start")
async def start_capture(background_tasks: BackgroundTasks):
    """Start motion capture session"""
    from .cameras import camera_manager
    
    if capture_session.is_running:
        raise HTTPException(status_code=400, detail="Session already running")
    
    # Create frame synchronizer
    camera_ids = camera_manager.list_cameras()
    
    if not camera_ids:
        raise HTTPException(status_code=400, detail="No cameras configured")
    
    frame_sync = FrameSynchronizer(camera_ids)
    
    # Start all cameras
    await camera_manager.start_all()
    
    # Start capture session
    await capture_session.start(camera_manager, frame_sync)
    
    return {"message": "Capture started", "cameras": camera_ids}


@router.post("/stop")
async def stop_capture():
    """Stop motion capture session"""
    from .cameras import camera_manager
    
    await capture_session.stop()
    await camera_manager.stop_all()
    
    return {"message": "Capture stopped", "frames": capture_session.frame_count}


@router.post("/record/start")
async def start_recording():
    """Start recording poses"""
    if not capture_session.is_running:
        raise HTTPException(status_code=400, detail="Session not running")
    
    capture_session.start_recording()
    return {"message": "Recording started"}


@router.post("/record/stop")
async def stop_recording():
    """Stop recording and return data"""
    poses = capture_session.stop_recording()
    return {
        "message": "Recording stopped",
        "frame_count": len(poses)
    }


@router.get("/status", response_model=SessionStatus)
async def get_session_status():
    """Get current session status"""
    duration = 0.0
    fps = 0.0
    
    if capture_session.start_time:
        duration = time.time() - capture_session.start_time
        if duration > 0:
            fps = capture_session.frame_count / duration
    
    return SessionStatus(
        is_running=capture_session.is_running,
        is_recording=capture_session.is_recording,
        frame_count=capture_session.frame_count,
        duration=duration,
        fps=fps
    )


@router.get("/quality")
async def get_reconstruction_quality():
    """Get current 3D reconstruction quality metrics"""
    from .cameras import camera_manager
    
    active_cameras = sum(1 for s in camera_manager.get_all_status() if s.is_running)
    total_cameras = len(camera_manager.list_cameras())
    
    # Get quality from triangulator if available
    quality_metrics = {
        "active_cameras": active_cameras,
        "total_cameras": total_cameras,
        "min_cameras_for_3d": 2,
        "optimal_cameras": 4,
        "camera_coverage": "good" if active_cameras >= 3 else "low" if active_cameras >= 2 else "insufficient",
        "recommendations": []
    }
    
    if active_cameras < 2:
        quality_metrics["recommendations"].append(
            "Необходимо минимум 2 камеры для 3D реконструкции"
        )
    elif active_cameras < 3:
        quality_metrics["recommendations"].append(
            "Добавьте 3-ю камеру для лучшего покрытия боковых видов"
        )
    elif active_cameras < 4:
        quality_metrics["recommendations"].append(
            "4 камеры обеспечат оптимальную точность"
        )
    
    if active_cameras >= 2:
        # Calculate theoretical accuracy improvement
        base_accuracy = 50  # mm at 2 cameras
        accuracy_per_camera = 10  # mm improvement per additional camera
        estimated_accuracy = max(10, base_accuracy - (active_cameras - 2) * accuracy_per_camera)
        quality_metrics["estimated_accuracy_mm"] = estimated_accuracy
    
    return quality_metrics

