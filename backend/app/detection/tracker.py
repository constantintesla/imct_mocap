"""
Multi-object tracking module using ByteTrack algorithm
"""
import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class TrackState(Enum):
    """Track lifecycle states"""
    NEW = 1        # Just created
    TRACKED = 2    # Actively tracked
    LOST = 3       # Temporarily lost
    REMOVED = 4    # Permanently removed


@dataclass
class TrackedPerson:
    """A tracked person with history"""
    track_id: int
    bbox: Tuple[float, float, float, float]  # x1, y1, x2, y2
    confidence: float
    state: TrackState
    age: int = 0  # Frames since creation
    hits: int = 0  # Successful detections
    time_since_update: int = 0  # Frames since last detection
    pose: Optional['Pose2D'] = None
    velocity: Optional[Tuple[float, float]] = None
    
    @property
    def center(self) -> Tuple[float, float]:
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)
    
    def to_tlwh(self) -> np.ndarray:
        """Convert to top-left, width, height format"""
        x1, y1, x2, y2 = self.bbox
        return np.array([x1, y1, x2 - x1, y2 - y1])


class KalmanFilter:
    """
    Simple Kalman filter for bounding box tracking.
    State: [x, y, w, h, vx, vy, vw, vh]
    """
    
    def __init__(self):
        # State transition matrix (constant velocity model)
        self.F = np.eye(8)
        self.F[0, 4] = 1  # x += vx
        self.F[1, 5] = 1  # y += vy
        self.F[2, 6] = 1  # w += vw
        self.F[3, 7] = 1  # h += vh
        
        # Measurement matrix (we only measure position)
        self.H = np.eye(4, 8)
        
        # Process noise
        self.Q = np.eye(8) * 0.01
        self.Q[4:, 4:] *= 10  # Higher noise for velocity
        
        # Measurement noise
        self.R = np.eye(4) * 1.0
        
        # State covariance
        self.P = np.eye(8) * 10
        
        # State vector
        self.x = np.zeros(8)
    
    def init(self, bbox: np.ndarray):
        """Initialize with first measurement"""
        self.x[:4] = bbox
        self.x[4:] = 0  # Zero initial velocity
        self.P = np.eye(8) * 10
    
    def predict(self) -> np.ndarray:
        """Predict next state"""
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        return self.x[:4]
    
    def update(self, bbox: np.ndarray):
        """Update with new measurement"""
        y = bbox - self.H @ self.x  # Innovation
        S = self.H @ self.P @ self.H.T + self.R  # Innovation covariance
        K = self.P @ self.H.T @ np.linalg.inv(S)  # Kalman gain
        
        self.x = self.x + K @ y
        self.P = (np.eye(8) - K @ self.H) @ self.P
        
        return self.x[:4]
    
    @property
    def velocity(self) -> Tuple[float, float]:
        return (self.x[4], self.x[5])


class Track:
    """Internal track representation"""
    
    _next_id = 1
    
    def __init__(self, bbox: np.ndarray, confidence: float):
        self.track_id = Track._next_id
        Track._next_id += 1
        
        self.kalman = KalmanFilter()
        self.kalman.init(bbox)
        
        self.confidence = confidence
        self.state = TrackState.NEW
        self.age = 0
        self.hits = 1
        self.time_since_update = 0
        self.pose = None
        
    def predict(self) -> np.ndarray:
        """Predict next position"""
        return self.kalman.predict()
    
    def update(self, bbox: np.ndarray, confidence: float):
        """Update with new detection"""
        self.kalman.update(bbox)
        self.confidence = confidence
        self.hits += 1
        self.time_since_update = 0
        
        if self.state == TrackState.NEW and self.hits >= 3:
            self.state = TrackState.TRACKED
        elif self.state == TrackState.LOST:
            self.state = TrackState.TRACKED
    
    def mark_lost(self):
        """Mark track as lost"""
        self.time_since_update += 1
        if self.state == TrackState.TRACKED:
            self.state = TrackState.LOST
    
    @property
    def bbox(self) -> Tuple[float, float, float, float]:
        """Get current bbox (x1, y1, x2, y2)"""
        x, y, w, h = self.kalman.x[:4]
        return (x, y, x + w, y + h)
    
    def to_tracked_person(self) -> TrackedPerson:
        """Convert to TrackedPerson dataclass"""
        return TrackedPerson(
            track_id=self.track_id,
            bbox=self.bbox,
            confidence=self.confidence,
            state=self.state,
            age=self.age,
            hits=self.hits,
            time_since_update=self.time_since_update,
            pose=self.pose,
            velocity=self.kalman.velocity
        )


def iou_batch(boxes1: np.ndarray, boxes2: np.ndarray) -> np.ndarray:
    """
    Calculate IoU between two sets of boxes.
    
    Args:
        boxes1: (N, 4) array of boxes [x1, y1, x2, y2]
        boxes2: (M, 4) array of boxes [x1, y1, x2, y2]
        
    Returns:
        (N, M) IoU matrix
    """
    N = boxes1.shape[0]
    M = boxes2.shape[0]
    
    # Expand dimensions for broadcasting
    boxes1 = boxes1[:, np.newaxis, :]  # (N, 1, 4)
    boxes2 = boxes2[np.newaxis, :, :]  # (1, M, 4)
    
    # Calculate intersection
    x1 = np.maximum(boxes1[..., 0], boxes2[..., 0])
    y1 = np.maximum(boxes1[..., 1], boxes2[..., 1])
    x2 = np.minimum(boxes1[..., 2], boxes2[..., 2])
    y2 = np.minimum(boxes1[..., 3], boxes2[..., 3])
    
    intersection = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)
    
    # Calculate union
    area1 = (boxes1[..., 2] - boxes1[..., 0]) * (boxes1[..., 3] - boxes1[..., 1])
    area2 = (boxes2[..., 2] - boxes2[..., 0]) * (boxes2[..., 3] - boxes2[..., 1])
    union = area1 + area2 - intersection
    
    return intersection / (union + 1e-6)


def linear_assignment(cost_matrix: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Solve linear assignment problem.
    
    Returns:
        matched_indices: (K, 2) array of matched (row, col) pairs
        unmatched_rows: indices of unmatched rows
        unmatched_cols: indices of unmatched cols
    """
    try:
        import lap
        _, x, y = lap.lapjv(cost_matrix, extend_cost=True)
        matched_indices = np.array([[i, x[i]] for i in range(len(x)) if x[i] >= 0])
    except ImportError:
        from scipy.optimize import linear_sum_assignment
        row_ind, col_ind = linear_sum_assignment(cost_matrix)
        matched_indices = np.column_stack((row_ind, col_ind))
    
    if len(matched_indices) == 0:
        matched_indices = np.empty((0, 2), dtype=int)
    
    unmatched_rows = np.setdiff1d(np.arange(cost_matrix.shape[0]), matched_indices[:, 0])
    unmatched_cols = np.setdiff1d(np.arange(cost_matrix.shape[1]), matched_indices[:, 1])
    
    return matched_indices, unmatched_rows, unmatched_cols


class ByteTracker:
    """
    ByteTrack multi-object tracker.
    
    Uses two-stage association:
    1. Match high-confidence detections with tracks
    2. Match remaining low-confidence detections
    """
    
    def __init__(
        self,
        track_buffer: int = 30,
        match_threshold: float = 0.8,
        high_threshold: float = 0.6,
        low_threshold: float = 0.1
    ):
        self.track_buffer = track_buffer
        self.match_threshold = match_threshold
        self.high_threshold = high_threshold
        self.low_threshold = low_threshold
        
        self.tracks: List[Track] = []
        self.frame_count = 0
    
    def update(self, detections: List['Detection']) -> List[TrackedPerson]:
        """
        Update tracker with new detections.
        
        Args:
            detections: List of Detection objects
            
        Returns:
            List of TrackedPerson objects
        """
        self.frame_count += 1
        
        # Convert detections to numpy
        if len(detections) == 0:
            det_boxes = np.empty((0, 4))
            det_scores = np.empty(0)
        else:
            det_boxes = np.array([d.bbox for d in detections])
            det_scores = np.array([d.confidence for d in detections])
        
        # Split detections by confidence
        high_mask = det_scores >= self.high_threshold
        low_mask = (det_scores >= self.low_threshold) & ~high_mask
        
        high_dets = det_boxes[high_mask]
        high_scores = det_scores[high_mask]
        low_dets = det_boxes[low_mask]
        low_scores = det_scores[low_mask]
        
        # Predict new positions for all tracks
        for track in self.tracks:
            track.predict()
        
        # First association: high-confidence detections with tracks
        if len(self.tracks) > 0 and len(high_dets) > 0:
            track_boxes = np.array([t.bbox for t in self.tracks])
            iou_matrix = iou_batch(track_boxes, high_dets)
            cost_matrix = 1 - iou_matrix
            
            matches, unmatched_tracks, unmatched_dets = linear_assignment(cost_matrix)
            
            # Filter matches by threshold
            valid_matches = []
            for m in matches:
                if iou_matrix[m[0], m[1]] >= self.match_threshold:
                    valid_matches.append(m)
                else:
                    unmatched_tracks = np.append(unmatched_tracks, m[0])
                    unmatched_dets = np.append(unmatched_dets, m[1])
            
            matches = np.array(valid_matches) if valid_matches else np.empty((0, 2), dtype=int)
        else:
            matches = np.empty((0, 2), dtype=int)
            unmatched_tracks = np.arange(len(self.tracks))
            unmatched_dets = np.arange(len(high_dets))
        
        # Update matched tracks
        for m in matches:
            bbox_tlwh = high_dets[m[1]][:4]
            bbox_tlwh = np.array([bbox_tlwh[0], bbox_tlwh[1], 
                                  bbox_tlwh[2] - bbox_tlwh[0], 
                                  bbox_tlwh[3] - bbox_tlwh[1]])
            self.tracks[m[0]].update(bbox_tlwh, high_scores[m[1]])
        
        # Second association: low-confidence detections with remaining tracks
        remaining_tracks = [self.tracks[i] for i in unmatched_tracks if self.tracks[i].state == TrackState.TRACKED]
        
        if len(remaining_tracks) > 0 and len(low_dets) > 0:
            track_boxes = np.array([t.bbox for t in remaining_tracks])
            iou_matrix = iou_batch(track_boxes, low_dets)
            cost_matrix = 1 - iou_matrix
            
            matches2, unmatched_tracks2, _ = linear_assignment(cost_matrix)
            
            for m in matches2:
                if iou_matrix[m[0], m[1]] >= 0.5:  # Lower threshold for second stage
                    bbox_tlwh = low_dets[m[1]][:4]
                    bbox_tlwh = np.array([bbox_tlwh[0], bbox_tlwh[1],
                                          bbox_tlwh[2] - bbox_tlwh[0],
                                          bbox_tlwh[3] - bbox_tlwh[1]])
                    remaining_tracks[m[0]].update(bbox_tlwh, low_scores[m[1]])
        
        # Mark unmatched tracks as lost
        for i in unmatched_tracks:
            self.tracks[i].mark_lost()
        
        # Create new tracks for unmatched high-confidence detections
        for i in unmatched_dets:
            bbox_tlwh = np.array([high_dets[i][0], high_dets[i][1],
                                  high_dets[i][2] - high_dets[i][0],
                                  high_dets[i][3] - high_dets[i][1]])
            new_track = Track(bbox_tlwh, high_scores[i])
            self.tracks.append(new_track)
        
        # Remove old lost tracks
        self.tracks = [
            t for t in self.tracks 
            if t.state != TrackState.REMOVED and t.time_since_update < self.track_buffer
        ]
        
        # Increment age
        for track in self.tracks:
            track.age += 1
        
        # Return tracked persons
        return [
            t.to_tracked_person() for t in self.tracks
            if t.state == TrackState.TRACKED
        ]
    
    def reset(self):
        """Reset tracker state"""
        self.tracks = []
        self.frame_count = 0
        Track._next_id = 1

