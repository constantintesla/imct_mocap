"""
Pose estimation module using MediaPipe and optional HRNet
"""
import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple
from enum import IntEnum
import logging

logger = logging.getLogger(__name__)


class MediaPipeLandmark(IntEnum):
    """MediaPipe pose landmark indices"""
    NOSE = 0
    LEFT_EYE_INNER = 1
    LEFT_EYE = 2
    LEFT_EYE_OUTER = 3
    RIGHT_EYE_INNER = 4
    RIGHT_EYE = 5
    RIGHT_EYE_OUTER = 6
    LEFT_EAR = 7
    RIGHT_EAR = 8
    MOUTH_LEFT = 9
    MOUTH_RIGHT = 10
    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12
    LEFT_ELBOW = 13
    RIGHT_ELBOW = 14
    LEFT_WRIST = 15
    RIGHT_WRIST = 16
    LEFT_PINKY = 17
    RIGHT_PINKY = 18
    LEFT_INDEX = 19
    RIGHT_INDEX = 20
    LEFT_THUMB = 21
    RIGHT_THUMB = 22
    LEFT_HIP = 23
    RIGHT_HIP = 24
    LEFT_KNEE = 25
    RIGHT_KNEE = 26
    LEFT_ANKLE = 27
    RIGHT_ANKLE = 28
    LEFT_HEEL = 29
    RIGHT_HEEL = 30
    LEFT_FOOT_INDEX = 31
    RIGHT_FOOT_INDEX = 32


# Skeleton connections for visualization
POSE_CONNECTIONS = [
    # Face
    (MediaPipeLandmark.NOSE, MediaPipeLandmark.LEFT_EYE_INNER),
    (MediaPipeLandmark.NOSE, MediaPipeLandmark.RIGHT_EYE_INNER),
    (MediaPipeLandmark.LEFT_EYE_INNER, MediaPipeLandmark.LEFT_EYE),
    (MediaPipeLandmark.LEFT_EYE, MediaPipeLandmark.LEFT_EYE_OUTER),
    (MediaPipeLandmark.RIGHT_EYE_INNER, MediaPipeLandmark.RIGHT_EYE),
    (MediaPipeLandmark.RIGHT_EYE, MediaPipeLandmark.RIGHT_EYE_OUTER),
    (MediaPipeLandmark.LEFT_EYE_OUTER, MediaPipeLandmark.LEFT_EAR),
    (MediaPipeLandmark.RIGHT_EYE_OUTER, MediaPipeLandmark.RIGHT_EAR),
    (MediaPipeLandmark.MOUTH_LEFT, MediaPipeLandmark.MOUTH_RIGHT),
    
    # Upper body
    (MediaPipeLandmark.LEFT_SHOULDER, MediaPipeLandmark.RIGHT_SHOULDER),
    (MediaPipeLandmark.LEFT_SHOULDER, MediaPipeLandmark.LEFT_ELBOW),
    (MediaPipeLandmark.LEFT_ELBOW, MediaPipeLandmark.LEFT_WRIST),
    (MediaPipeLandmark.RIGHT_SHOULDER, MediaPipeLandmark.RIGHT_ELBOW),
    (MediaPipeLandmark.RIGHT_ELBOW, MediaPipeLandmark.RIGHT_WRIST),
    
    # Hands
    (MediaPipeLandmark.LEFT_WRIST, MediaPipeLandmark.LEFT_PINKY),
    (MediaPipeLandmark.LEFT_WRIST, MediaPipeLandmark.LEFT_INDEX),
    (MediaPipeLandmark.LEFT_WRIST, MediaPipeLandmark.LEFT_THUMB),
    (MediaPipeLandmark.RIGHT_WRIST, MediaPipeLandmark.RIGHT_PINKY),
    (MediaPipeLandmark.RIGHT_WRIST, MediaPipeLandmark.RIGHT_INDEX),
    (MediaPipeLandmark.RIGHT_WRIST, MediaPipeLandmark.RIGHT_THUMB),
    
    # Torso
    (MediaPipeLandmark.LEFT_SHOULDER, MediaPipeLandmark.LEFT_HIP),
    (MediaPipeLandmark.RIGHT_SHOULDER, MediaPipeLandmark.RIGHT_HIP),
    (MediaPipeLandmark.LEFT_HIP, MediaPipeLandmark.RIGHT_HIP),
    
    # Lower body
    (MediaPipeLandmark.LEFT_HIP, MediaPipeLandmark.LEFT_KNEE),
    (MediaPipeLandmark.LEFT_KNEE, MediaPipeLandmark.LEFT_ANKLE),
    (MediaPipeLandmark.RIGHT_HIP, MediaPipeLandmark.RIGHT_KNEE),
    (MediaPipeLandmark.RIGHT_KNEE, MediaPipeLandmark.RIGHT_ANKLE),
    
    # Feet
    (MediaPipeLandmark.LEFT_ANKLE, MediaPipeLandmark.LEFT_HEEL),
    (MediaPipeLandmark.LEFT_ANKLE, MediaPipeLandmark.LEFT_FOOT_INDEX),
    (MediaPipeLandmark.LEFT_HEEL, MediaPipeLandmark.LEFT_FOOT_INDEX),
    (MediaPipeLandmark.RIGHT_ANKLE, MediaPipeLandmark.RIGHT_HEEL),
    (MediaPipeLandmark.RIGHT_ANKLE, MediaPipeLandmark.RIGHT_FOOT_INDEX),
    (MediaPipeLandmark.RIGHT_HEEL, MediaPipeLandmark.RIGHT_FOOT_INDEX),
]


@dataclass
class Keypoint:
    """A single pose keypoint"""
    x: float  # Normalized x coordinate (0-1)
    y: float  # Normalized y coordinate (0-1)
    z: float  # Relative depth (MediaPipe specific)
    visibility: float  # Confidence/visibility score (0-1)
    name: str = ""
    
    def to_pixel(self, width: int, height: int) -> Tuple[int, int]:
        """Convert to pixel coordinates"""
        return (int(self.x * width), int(self.y * height))
    
    @property
    def is_visible(self) -> bool:
        return self.visibility > 0.5


@dataclass
class Pose2D:
    """2D pose estimation result"""
    keypoints: List[Keypoint]
    bbox: Optional[Tuple[float, float, float, float]] = None  # x1, y1, x2, y2
    confidence: float = 1.0
    person_id: Optional[int] = None
    
    def __len__(self) -> int:
        return len(self.keypoints)
    
    def get_keypoint(self, landmark: MediaPipeLandmark) -> Optional[Keypoint]:
        """Get keypoint by landmark enum"""
        idx = int(landmark)
        if 0 <= idx < len(self.keypoints):
            return self.keypoints[idx]
        return None
    
    def to_numpy(self) -> np.ndarray:
        """Convert to numpy array (N, 4) - x, y, z, visibility"""
        return np.array([
            [kp.x, kp.y, kp.z, kp.visibility]
            for kp in self.keypoints
        ])
    
    def get_visible_keypoints(self) -> List[Tuple[int, Keypoint]]:
        """Get list of (index, keypoint) for visible keypoints"""
        return [
            (i, kp) for i, kp in enumerate(self.keypoints)
            if kp.is_visible
        ]


class PoseEstimator:
    """
    2D pose estimation using MediaPipe.
    Extracts 33 body landmarks per person.
    """
    
    def __init__(
        self,
        model_complexity: int = 1,  # 0, 1, or 2
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        enable_segmentation: bool = False
    ):
        self.model_complexity = model_complexity
        self.min_detection_confidence = min_detection_confidence
        self.min_tracking_confidence = min_tracking_confidence
        self.enable_segmentation = enable_segmentation
        self._pose = None
        
    def _load_model(self):
        """Lazy load MediaPipe pose model"""
        if self._pose is None:
            try:
                import mediapipe as mp
                self._mp_pose = mp.solutions.pose
                self._pose = self._mp_pose.Pose(
                    static_image_mode=False,
                    model_complexity=self.model_complexity,
                    enable_segmentation=self.enable_segmentation,
                    min_detection_confidence=self.min_detection_confidence,
                    min_tracking_confidence=self.min_tracking_confidence
                )
                logger.info(f"Loaded MediaPipe Pose model (complexity={self.model_complexity})")
            except Exception as e:
                logger.error(f"Failed to load MediaPipe: {e}")
                raise
    
    def estimate(self, image: np.ndarray) -> Optional[Pose2D]:
        """
        Estimate pose for a single person in the image.
        
        Args:
            image: BGR image as numpy array
            
        Returns:
            Pose2D object or None if no person detected
        """
        self._load_model()
        
        # MediaPipe expects RGB
        import cv2
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        results = self._pose.process(rgb_image)
        
        if results.pose_landmarks is None:
            return None
        
        keypoints = []
        landmarks = results.pose_landmarks.landmark
        
        for i, landmark in enumerate(landmarks):
            name = MediaPipeLandmark(i).name if i < 33 else f"POINT_{i}"
            keypoint = Keypoint(
                x=landmark.x,
                y=landmark.y,
                z=landmark.z,
                visibility=landmark.visibility,
                name=name
            )
            keypoints.append(keypoint)
        
        # Calculate bounding box from landmarks
        xs = [kp.x for kp in keypoints if kp.visibility > 0.3]
        ys = [kp.y for kp in keypoints if kp.visibility > 0.3]
        
        if xs and ys:
            bbox = (min(xs), min(ys), max(xs), max(ys))
        else:
            bbox = None
        
        return Pose2D(
            keypoints=keypoints,
            bbox=bbox,
            confidence=np.mean([kp.visibility for kp in keypoints])
        )
    
    def estimate_in_bbox(
        self, 
        image: np.ndarray, 
        bbox: Tuple[float, float, float, float]
    ) -> Optional[Pose2D]:
        """
        Estimate pose within a specific bounding box (for multi-person).
        
        Args:
            image: Full BGR image
            bbox: Bounding box (x1, y1, x2, y2) in pixel coordinates
            
        Returns:
            Pose2D object with coordinates relative to full image
        """
        x1, y1, x2, y2 = map(int, bbox)
        h, w = image.shape[:2]
        
        # Expand bbox slightly for better pose estimation
        pad = 0.1
        box_w, box_h = x2 - x1, y2 - y1
        x1 = max(0, int(x1 - box_w * pad))
        y1 = max(0, int(y1 - box_h * pad))
        x2 = min(w, int(x2 + box_w * pad))
        y2 = min(h, int(y2 + box_h * pad))
        
        # Crop image
        cropped = image[y1:y2, x1:x2]
        
        # Estimate pose
        pose = self.estimate(cropped)
        
        if pose is None:
            return None
        
        # Convert coordinates back to full image space
        crop_w, crop_h = x2 - x1, y2 - y1
        
        for kp in pose.keypoints:
            # Convert from normalized crop coords to full image normalized coords
            kp.x = (kp.x * crop_w + x1) / w
            kp.y = (kp.y * crop_h + y1) / h
        
        # Update bbox
        if pose.bbox:
            bx1, by1, bx2, by2 = pose.bbox
            pose.bbox = (
                (bx1 * crop_w + x1) / w,
                (by1 * crop_h + y1) / h,
                (bx2 * crop_w + x1) / w,
                (by2 * crop_h + y1) / h
            )
        
        return pose
    
    def close(self):
        """Release resources"""
        if self._pose:
            self._pose.close()
            self._pose = None


class MultiPersonPoseEstimator:
    """
    Multi-person pose estimation.
    Combines person detection with per-person pose estimation.
    """
    
    def __init__(
        self,
        detector: 'PersonDetector' = None,
        pose_estimator: PoseEstimator = None
    ):
        from .detector import PersonDetector
        self.detector = detector or PersonDetector()
        self.pose_estimator = pose_estimator or PoseEstimator()
    
    def estimate(self, image: np.ndarray) -> List[Pose2D]:
        """
        Estimate poses for all persons in the image.
        
        Args:
            image: BGR image
            
        Returns:
            List of Pose2D objects
        """
        # Detect persons
        detections = self.detector.detect(image)
        
        poses = []
        for i, detection in enumerate(detections):
            pose = self.pose_estimator.estimate_in_bbox(image, detection.bbox)
            if pose:
                pose.person_id = i
                pose.bbox = (
                    detection.bbox[0] / image.shape[1],
                    detection.bbox[1] / image.shape[0],
                    detection.bbox[2] / image.shape[1],
                    detection.bbox[3] / image.shape[0]
                )
                poses.append(pose)
        
        return poses
    
    def close(self):
        """Release resources"""
        self.pose_estimator.close()

