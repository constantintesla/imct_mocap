"""
Base exporter class and motion data structures
"""
import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from pathlib import Path
from abc import ABC, abstractmethod
import logging

from ..reconstruction.pose_3d import Pose3D, JointType
from ..reconstruction.skeleton import SkeletonDefinition, SkeletonType

logger = logging.getLogger(__name__)


@dataclass
class MotionFrame:
    """A single frame of motion data"""
    timestamp: float
    positions: np.ndarray  # (num_joints, 3) world positions
    rotations: np.ndarray  # (num_joints, 3) euler angles
    root_position: np.ndarray  # (3,) root world position
    root_rotation: np.ndarray  # (3,) root euler rotation


@dataclass
class MotionData:
    """Complete motion capture data for export"""
    name: str
    fps: float
    frames: List[MotionFrame]
    skeleton_type: SkeletonType
    joint_names: List[str]
    joint_parents: List[int]  # Parent indices (-1 for root)
    joint_offsets: np.ndarray  # (num_joints, 3) T-pose offsets
    
    @property
    def num_frames(self) -> int:
        return len(self.frames)
    
    @property
    def num_joints(self) -> int:
        return len(self.joint_names)
    
    @property
    def duration(self) -> float:
        if not self.frames:
            return 0.0
        return self.frames[-1].timestamp - self.frames[0].timestamp
    
    def get_position_array(self) -> np.ndarray:
        """Get all positions as (num_frames, num_joints, 3) array"""
        return np.array([f.positions for f in self.frames])
    
    def get_rotation_array(self) -> np.ndarray:
        """Get all rotations as (num_frames, num_joints, 3) array"""
        return np.array([f.rotations for f in self.frames])
    
    @classmethod
    def from_poses(
        cls,
        poses: List[Pose3D],
        name: str = "motion",
        fps: float = 30.0,
        skeleton_type: SkeletonType = SkeletonType.MEDIAPIPE_33
    ) -> 'MotionData':
        """Create MotionData from a list of Pose3D objects"""
        from ..reconstruction.skeleton import SKELETON_DEFINITIONS
        
        skeleton_def = SKELETON_DEFINITIONS.get(skeleton_type)
        if not skeleton_def:
            raise ValueError(f"Unknown skeleton type: {skeleton_type}")
        
        joint_names = [j.name for j in skeleton_def.joints]
        joint_parents = [j.parent_index for j in skeleton_def.joints]
        
        # Calculate offsets from first pose (T-pose approximation)
        if poses:
            first_pose = poses[0]
            offsets = np.zeros((skeleton_def.num_joints, 3))
            
            for joint in skeleton_def.joints:
                if joint.parent_index >= 0:
                    parent_jt = JointType(joint.parent_index) if joint.parent_index < len(JointType) else None
                    child_jt = JointType(joint.index) if joint.index < len(JointType) else None
                    
                    if parent_jt in first_pose.joints and child_jt in first_pose.joints:
                        parent_pos = first_pose.joints[parent_jt].position
                        child_pos = first_pose.joints[child_jt].position
                        offsets[joint.index] = child_pos - parent_pos
        else:
            offsets = np.zeros((skeleton_def.num_joints, 3))
        
        # Convert poses to frames
        frames = []
        for pose in poses:
            positions = pose.to_numpy()
            
            # Calculate rotations from positions
            rotations = np.zeros((skeleton_def.num_joints, 3))
            for joint in skeleton_def.joints:
                if joint.parent_index >= 0:
                    parent_pos = positions[joint.parent_index]
                    joint_pos = positions[joint.index]
                    
                    direction = joint_pos - parent_pos
                    length = np.linalg.norm(direction)
                    
                    if length > 1e-6:
                        direction /= length
                        pitch = np.arcsin(np.clip(-direction[1], -1, 1))
                        yaw = np.arctan2(direction[0], direction[2])
                        rotations[joint.index] = [pitch, yaw, 0]
            
            # Root position and rotation
            root_position = positions[skeleton_def.root_index]
            root_rotation = rotations[skeleton_def.root_index]
            
            frame = MotionFrame(
                timestamp=pose.timestamp,
                positions=positions,
                rotations=rotations,
                root_position=root_position,
                root_rotation=root_rotation
            )
            frames.append(frame)
        
        return cls(
            name=name,
            fps=fps,
            frames=frames,
            skeleton_type=skeleton_type,
            joint_names=joint_names,
            joint_parents=joint_parents,
            joint_offsets=offsets
        )


class BaseExporter(ABC):
    """Base class for motion data exporters"""
    
    def __init__(self, output_dir: str = "exports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    @abstractmethod
    def export(self, motion_data: MotionData, filename: str) -> Path:
        """
        Export motion data to file.
        
        Args:
            motion_data: Motion capture data
            filename: Output filename (without extension)
            
        Returns:
            Path to exported file
        """
        pass
    
    @property
    @abstractmethod
    def file_extension(self) -> str:
        """Get the file extension for this exporter"""
        pass
    
    def _get_output_path(self, filename: str) -> Path:
        """Get full output path with extension"""
        return self.output_dir / f"{filename}.{self.file_extension}"

