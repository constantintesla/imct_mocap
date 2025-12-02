"""
Skeleton model definitions for various motion capture formats
"""
import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class SkeletonType(Enum):
    """Supported skeleton formats"""
    MEDIAPIPE_33 = "mediapipe_33"
    COCO_17 = "coco_17"
    BODY_25 = "body_25"
    SMPL_24 = "smpl_24"
    CUSTOM = "custom"


@dataclass
class JointDefinition:
    """Definition of a joint in a skeleton"""
    index: int
    name: str
    parent_index: int = -1  # -1 for root
    offset: np.ndarray = field(default_factory=lambda: np.zeros(3))
    rotation_order: str = "XYZ"


@dataclass
class SkeletonDefinition:
    """Complete skeleton definition"""
    name: str
    skeleton_type: SkeletonType
    joints: List[JointDefinition]
    connections: List[Tuple[int, int]]  # Pairs of joint indices
    root_index: int = 0
    
    def __post_init__(self):
        self._joint_by_name: Dict[str, JointDefinition] = {
            j.name: j for j in self.joints
        }
        self._joint_by_index: Dict[int, JointDefinition] = {
            j.index: j for j in self.joints
        }
    
    def get_joint_by_name(self, name: str) -> Optional[JointDefinition]:
        return self._joint_by_name.get(name)
    
    def get_joint_by_index(self, index: int) -> Optional[JointDefinition]:
        return self._joint_by_index.get(index)
    
    @property
    def num_joints(self) -> int:
        return len(self.joints)


# MediaPipe 33-point skeleton definition
MEDIAPIPE_SKELETON = SkeletonDefinition(
    name="MediaPipe Pose",
    skeleton_type=SkeletonType.MEDIAPIPE_33,
    joints=[
        JointDefinition(0, "nose"),
        JointDefinition(1, "left_eye_inner"),
        JointDefinition(2, "left_eye"),
        JointDefinition(3, "left_eye_outer"),
        JointDefinition(4, "right_eye_inner"),
        JointDefinition(5, "right_eye"),
        JointDefinition(6, "right_eye_outer"),
        JointDefinition(7, "left_ear"),
        JointDefinition(8, "right_ear"),
        JointDefinition(9, "mouth_left"),
        JointDefinition(10, "mouth_right"),
        JointDefinition(11, "left_shoulder"),
        JointDefinition(12, "right_shoulder"),
        JointDefinition(13, "left_elbow", parent_index=11),
        JointDefinition(14, "right_elbow", parent_index=12),
        JointDefinition(15, "left_wrist", parent_index=13),
        JointDefinition(16, "right_wrist", parent_index=14),
        JointDefinition(17, "left_pinky", parent_index=15),
        JointDefinition(18, "right_pinky", parent_index=16),
        JointDefinition(19, "left_index", parent_index=15),
        JointDefinition(20, "right_index", parent_index=16),
        JointDefinition(21, "left_thumb", parent_index=15),
        JointDefinition(22, "right_thumb", parent_index=16),
        JointDefinition(23, "left_hip"),
        JointDefinition(24, "right_hip"),
        JointDefinition(25, "left_knee", parent_index=23),
        JointDefinition(26, "right_knee", parent_index=24),
        JointDefinition(27, "left_ankle", parent_index=25),
        JointDefinition(28, "right_ankle", parent_index=26),
        JointDefinition(29, "left_heel", parent_index=27),
        JointDefinition(30, "right_heel", parent_index=28),
        JointDefinition(31, "left_foot_index", parent_index=27),
        JointDefinition(32, "right_foot_index", parent_index=28),
    ],
    connections=[
        (0, 1), (1, 2), (2, 3), (3, 7),  # Left face
        (0, 4), (4, 5), (5, 6), (6, 8),  # Right face
        (9, 10),  # Mouth
        (11, 12),  # Shoulders
        (11, 13), (13, 15), (15, 17), (15, 19), (15, 21),  # Left arm
        (12, 14), (14, 16), (16, 18), (16, 20), (16, 22),  # Right arm
        (11, 23), (12, 24),  # Torso
        (23, 24),  # Hips
        (23, 25), (25, 27), (27, 29), (27, 31), (29, 31),  # Left leg
        (24, 26), (26, 28), (28, 30), (28, 32), (30, 32),  # Right leg
    ],
    root_index=0
)


# COCO 17-point skeleton definition
COCO_SKELETON = SkeletonDefinition(
    name="COCO Keypoints",
    skeleton_type=SkeletonType.COCO_17,
    joints=[
        JointDefinition(0, "nose"),
        JointDefinition(1, "left_eye"),
        JointDefinition(2, "right_eye"),
        JointDefinition(3, "left_ear"),
        JointDefinition(4, "right_ear"),
        JointDefinition(5, "left_shoulder"),
        JointDefinition(6, "right_shoulder"),
        JointDefinition(7, "left_elbow", parent_index=5),
        JointDefinition(8, "right_elbow", parent_index=6),
        JointDefinition(9, "left_wrist", parent_index=7),
        JointDefinition(10, "right_wrist", parent_index=8),
        JointDefinition(11, "left_hip"),
        JointDefinition(12, "right_hip"),
        JointDefinition(13, "left_knee", parent_index=11),
        JointDefinition(14, "right_knee", parent_index=12),
        JointDefinition(15, "left_ankle", parent_index=13),
        JointDefinition(16, "right_ankle", parent_index=14),
    ],
    connections=[
        (0, 1), (0, 2), (1, 3), (2, 4),  # Head
        (5, 6),  # Shoulders
        (5, 7), (7, 9),  # Left arm
        (6, 8), (8, 10),  # Right arm
        (5, 11), (6, 12),  # Torso
        (11, 12),  # Hips
        (11, 13), (13, 15),  # Left leg
        (12, 14), (14, 16),  # Right leg
    ],
    root_index=0
)


# Body25 (OpenPose) skeleton definition
BODY25_SKELETON = SkeletonDefinition(
    name="Body25",
    skeleton_type=SkeletonType.BODY_25,
    joints=[
        JointDefinition(0, "nose"),
        JointDefinition(1, "neck"),
        JointDefinition(2, "right_shoulder"),
        JointDefinition(3, "right_elbow", parent_index=2),
        JointDefinition(4, "right_wrist", parent_index=3),
        JointDefinition(5, "left_shoulder"),
        JointDefinition(6, "left_elbow", parent_index=5),
        JointDefinition(7, "left_wrist", parent_index=6),
        JointDefinition(8, "mid_hip"),
        JointDefinition(9, "right_hip"),
        JointDefinition(10, "right_knee", parent_index=9),
        JointDefinition(11, "right_ankle", parent_index=10),
        JointDefinition(12, "left_hip"),
        JointDefinition(13, "left_knee", parent_index=12),
        JointDefinition(14, "left_ankle", parent_index=13),
        JointDefinition(15, "right_eye"),
        JointDefinition(16, "left_eye"),
        JointDefinition(17, "right_ear"),
        JointDefinition(18, "left_ear"),
        JointDefinition(19, "left_big_toe", parent_index=14),
        JointDefinition(20, "left_small_toe", parent_index=14),
        JointDefinition(21, "left_heel", parent_index=14),
        JointDefinition(22, "right_big_toe", parent_index=11),
        JointDefinition(23, "right_small_toe", parent_index=11),
        JointDefinition(24, "right_heel", parent_index=11),
    ],
    connections=[
        (0, 1), (0, 15), (0, 16), (15, 17), (16, 18),  # Head
        (1, 2), (2, 3), (3, 4),  # Right arm
        (1, 5), (5, 6), (6, 7),  # Left arm
        (1, 8),  # Spine
        (8, 9), (9, 10), (10, 11), (11, 22), (11, 23), (11, 24),  # Right leg
        (8, 12), (12, 13), (13, 14), (14, 19), (14, 20), (14, 21),  # Left leg
    ],
    root_index=8
)


# Dictionary of all skeleton definitions
SKELETON_DEFINITIONS = {
    SkeletonType.MEDIAPIPE_33: MEDIAPIPE_SKELETON,
    SkeletonType.COCO_17: COCO_SKELETON,
    SkeletonType.BODY_25: BODY25_SKELETON,
}


class SkeletonModel:
    """
    Skeleton model that manages joint hierarchy and transformations.
    """
    
    def __init__(self, definition: SkeletonDefinition):
        self.definition = definition
        self._positions: np.ndarray = np.zeros((definition.num_joints, 3))
        self._rotations: np.ndarray = np.zeros((definition.num_joints, 3))  # Euler angles
        self._confidences: np.ndarray = np.zeros(definition.num_joints)
    
    def update_positions(self, positions: np.ndarray, confidences: Optional[np.ndarray] = None):
        """Update joint positions"""
        n = min(len(positions), self.definition.num_joints)
        self._positions[:n] = positions[:n]
        
        if confidences is not None:
            self._confidences[:n] = confidences[:n]
    
    def get_positions(self) -> np.ndarray:
        """Get all joint positions"""
        return self._positions.copy()
    
    def get_joint_position(self, joint_name: str) -> Optional[np.ndarray]:
        """Get position of a specific joint"""
        joint = self.definition.get_joint_by_name(joint_name)
        if joint:
            return self._positions[joint.index].copy()
        return None
    
    def get_bone_vectors(self) -> List[Tuple[np.ndarray, np.ndarray]]:
        """Get all bone vectors as (start, end) pairs"""
        bones = []
        for start_idx, end_idx in self.definition.connections:
            bones.append((
                self._positions[start_idx],
                self._positions[end_idx]
            ))
        return bones
    
    def calculate_rotations(self) -> np.ndarray:
        """
        Calculate joint rotations from positions.
        Returns euler angles for each joint.
        """
        rotations = np.zeros((self.definition.num_joints, 3))
        
        for joint in self.definition.joints:
            if joint.parent_index < 0:
                continue
            
            parent_pos = self._positions[joint.parent_index]
            joint_pos = self._positions[joint.index]
            
            # Calculate direction vector
            direction = joint_pos - parent_pos
            length = np.linalg.norm(direction)
            
            if length < 1e-6:
                continue
            
            direction /= length
            
            # Calculate euler angles (simplified)
            pitch = np.arcsin(-direction[1])
            yaw = np.arctan2(direction[0], direction[2])
            
            rotations[joint.index] = [pitch, yaw, 0]
        
        self._rotations = rotations
        return rotations
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization"""
        return {
            "skeleton_type": self.definition.skeleton_type.value,
            "joints": [
                {
                    "name": j.name,
                    "index": j.index,
                    "position": self._positions[j.index].tolist(),
                    "rotation": self._rotations[j.index].tolist(),
                    "confidence": float(self._confidences[j.index])
                }
                for j in self.definition.joints
            ],
            "connections": self.definition.connections
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'SkeletonModel':
        """Create from dictionary"""
        skel_type = SkeletonType(data["skeleton_type"])
        definition = SKELETON_DEFINITIONS.get(skel_type)
        
        if not definition:
            raise ValueError(f"Unknown skeleton type: {skel_type}")
        
        model = cls(definition)
        
        positions = np.zeros((definition.num_joints, 3))
        confidences = np.zeros(definition.num_joints)
        
        for joint_data in data["joints"]:
            idx = joint_data["index"]
            if idx < definition.num_joints:
                positions[idx] = joint_data["position"]
                confidences[idx] = joint_data.get("confidence", 1.0)
        
        model.update_positions(positions, confidences)
        return model


def convert_skeleton(
    positions: np.ndarray,
    from_type: SkeletonType,
    to_type: SkeletonType
) -> np.ndarray:
    """
    Convert joint positions between skeleton formats.
    
    Args:
        positions: Joint positions in source format
        from_type: Source skeleton type
        to_type: Target skeleton type
        
    Returns:
        Joint positions in target format
    """
    # Define mappings between skeleton types
    MAPPINGS = {
        (SkeletonType.MEDIAPIPE_33, SkeletonType.COCO_17): {
            0: 0,   # nose
            2: 1,   # left_eye
            5: 2,   # right_eye
            7: 3,   # left_ear
            8: 4,   # right_ear
            11: 5,  # left_shoulder
            12: 6,  # right_shoulder
            13: 7,  # left_elbow
            14: 8,  # right_elbow
            15: 9,  # left_wrist
            16: 10, # right_wrist
            23: 11, # left_hip
            24: 12, # right_hip
            25: 13, # left_knee
            26: 14, # right_knee
            27: 15, # left_ankle
            28: 16, # right_ankle
        },
    }
    
    mapping_key = (from_type, to_type)
    
    if mapping_key not in MAPPINGS:
        raise ValueError(f"No mapping defined from {from_type} to {to_type}")
    
    mapping = MAPPINGS[mapping_key]
    target_def = SKELETON_DEFINITIONS[to_type]
    
    result = np.zeros((target_def.num_joints, 3))
    
    for src_idx, tgt_idx in mapping.items():
        if src_idx < len(positions):
            result[tgt_idx] = positions[src_idx]
    
    return result

