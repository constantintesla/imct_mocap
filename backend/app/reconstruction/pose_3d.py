"""
3D pose representation and processing
"""
import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import IntEnum
import logging

logger = logging.getLogger(__name__)


class JointType(IntEnum):
    """Standard joint types for 3D skeleton"""
    # Core
    PELVIS = 0
    SPINE = 1
    SPINE1 = 2
    SPINE2 = 3
    NECK = 4
    HEAD = 5
    
    # Left arm
    LEFT_SHOULDER = 6
    LEFT_ELBOW = 7
    LEFT_WRIST = 8
    LEFT_HAND = 9
    
    # Right arm
    RIGHT_SHOULDER = 10
    RIGHT_ELBOW = 11
    RIGHT_WRIST = 12
    RIGHT_HAND = 13
    
    # Left leg
    LEFT_HIP = 14
    LEFT_KNEE = 15
    LEFT_ANKLE = 16
    LEFT_FOOT = 17
    
    # Right leg
    RIGHT_HIP = 18
    RIGHT_KNEE = 19
    RIGHT_ANKLE = 20
    RIGHT_FOOT = 21


# MediaPipe to standard joint mapping
MEDIAPIPE_TO_STANDARD = {
    0: JointType.HEAD,  # NOSE -> HEAD (approximate)
    11: JointType.LEFT_SHOULDER,
    12: JointType.RIGHT_SHOULDER,
    13: JointType.LEFT_ELBOW,
    14: JointType.RIGHT_ELBOW,
    15: JointType.LEFT_WRIST,
    16: JointType.RIGHT_WRIST,
    23: JointType.LEFT_HIP,
    24: JointType.RIGHT_HIP,
    25: JointType.LEFT_KNEE,
    26: JointType.RIGHT_KNEE,
    27: JointType.LEFT_ANKLE,
    28: JointType.RIGHT_ANKLE,
}


@dataclass
class Joint:
    """A single joint in 3D space"""
    position: np.ndarray  # 3D position (x, y, z)
    confidence: float = 1.0
    joint_type: Optional[JointType] = None
    velocity: Optional[np.ndarray] = None  # 3D velocity
    
    def __post_init__(self):
        self.position = np.array(self.position, dtype=np.float32)
        if self.velocity is not None:
            self.velocity = np.array(self.velocity, dtype=np.float32)
    
    @property
    def x(self) -> float:
        return self.position[0]
    
    @property
    def y(self) -> float:
        return self.position[1]
    
    @property
    def z(self) -> float:
        return self.position[2]


@dataclass
class Bone:
    """A bone connecting two joints"""
    start_joint: JointType
    end_joint: JointType
    name: str = ""
    
    @property
    def length(self) -> float:
        """Calculate bone length (requires joint positions)"""
        # This is set externally when we have actual joint data
        return getattr(self, '_length', 0.0)


# Standard skeleton bone definitions
STANDARD_BONES = [
    Bone(JointType.PELVIS, JointType.SPINE, "spine_lower"),
    Bone(JointType.SPINE, JointType.SPINE1, "spine_middle"),
    Bone(JointType.SPINE1, JointType.SPINE2, "spine_upper"),
    Bone(JointType.SPINE2, JointType.NECK, "neck_lower"),
    Bone(JointType.NECK, JointType.HEAD, "neck_upper"),
    
    # Left arm
    Bone(JointType.SPINE2, JointType.LEFT_SHOULDER, "left_clavicle"),
    Bone(JointType.LEFT_SHOULDER, JointType.LEFT_ELBOW, "left_upper_arm"),
    Bone(JointType.LEFT_ELBOW, JointType.LEFT_WRIST, "left_forearm"),
    Bone(JointType.LEFT_WRIST, JointType.LEFT_HAND, "left_hand"),
    
    # Right arm
    Bone(JointType.SPINE2, JointType.RIGHT_SHOULDER, "right_clavicle"),
    Bone(JointType.RIGHT_SHOULDER, JointType.RIGHT_ELBOW, "right_upper_arm"),
    Bone(JointType.RIGHT_ELBOW, JointType.RIGHT_WRIST, "right_forearm"),
    Bone(JointType.RIGHT_WRIST, JointType.RIGHT_HAND, "right_hand"),
    
    # Left leg
    Bone(JointType.PELVIS, JointType.LEFT_HIP, "left_hip"),
    Bone(JointType.LEFT_HIP, JointType.LEFT_KNEE, "left_thigh"),
    Bone(JointType.LEFT_KNEE, JointType.LEFT_ANKLE, "left_shin"),
    Bone(JointType.LEFT_ANKLE, JointType.LEFT_FOOT, "left_foot"),
    
    # Right leg
    Bone(JointType.PELVIS, JointType.RIGHT_HIP, "right_hip"),
    Bone(JointType.RIGHT_HIP, JointType.RIGHT_KNEE, "right_thigh"),
    Bone(JointType.RIGHT_KNEE, JointType.RIGHT_ANKLE, "right_shin"),
    Bone(JointType.RIGHT_ANKLE, JointType.RIGHT_FOOT, "right_foot"),
]


@dataclass
class Pose3D:
    """A complete 3D pose at a single timestamp"""
    timestamp: float
    joints: Dict[JointType, Joint]
    person_id: int = 0
    confidence: float = 1.0
    
    def __len__(self) -> int:
        return len(self.joints)
    
    def get_joint(self, joint_type: JointType) -> Optional[Joint]:
        return self.joints.get(joint_type)
    
    def to_numpy(self) -> np.ndarray:
        """Convert to numpy array (N, 3)"""
        positions = []
        for jt in JointType:
            if jt in self.joints:
                positions.append(self.joints[jt].position)
            else:
                positions.append(np.array([0, 0, 0], dtype=np.float32))
        return np.array(positions)
    
    @classmethod
    def from_numpy(cls, positions: np.ndarray, timestamp: float = 0.0) -> 'Pose3D':
        """Create from numpy array (N, 3)"""
        joints = {}
        for i, jt in enumerate(JointType):
            if i < len(positions):
                joints[jt] = Joint(position=positions[i], joint_type=jt)
        return cls(timestamp=timestamp, joints=joints)
    
    def get_center_of_mass(self) -> np.ndarray:
        """Calculate approximate center of mass"""
        if JointType.PELVIS in self.joints:
            return self.joints[JointType.PELVIS].position
        
        # Fallback: average of all joints
        positions = [j.position for j in self.joints.values()]
        return np.mean(positions, axis=0)
    
    def get_bone_length(self, bone: Bone) -> Optional[float]:
        """Calculate length of a bone"""
        start = self.joints.get(bone.start_joint)
        end = self.joints.get(bone.end_joint)
        
        if start is None or end is None:
            return None
        
        return np.linalg.norm(end.position - start.position)


class Skeleton3D:
    """
    3D skeleton with temporal smoothing and constraint enforcement.
    """
    
    def __init__(
        self,
        person_id: int = 0,
        smoothing_window: int = 5,
        bone_length_constraints: bool = True
    ):
        self.person_id = person_id
        self.smoothing_window = smoothing_window
        self.bone_length_constraints = bone_length_constraints
        
        self._pose_history: List[Pose3D] = []
        self._reference_bone_lengths: Dict[str, float] = {}
        
    def update(self, pose: Pose3D) -> Pose3D:
        """
        Update skeleton with new pose.
        Applies smoothing and optional constraints.
        """
        # Add to history
        self._pose_history.append(pose)
        
        # Keep only recent history
        if len(self._pose_history) > self.smoothing_window * 2:
            self._pose_history = self._pose_history[-self.smoothing_window * 2:]
        
        # Apply temporal smoothing
        smoothed_pose = self._smooth_pose(pose)
        
        # Apply bone length constraints
        if self.bone_length_constraints:
            smoothed_pose = self._apply_bone_constraints(smoothed_pose)
        
        return smoothed_pose
    
    def _smooth_pose(self, current_pose: Pose3D) -> Pose3D:
        """Apply temporal smoothing using moving average"""
        if len(self._pose_history) < 2:
            return current_pose
        
        # Get recent poses
        recent = self._pose_history[-self.smoothing_window:]
        
        # Smooth each joint
        smoothed_joints = {}
        
        for jt in current_pose.joints.keys():
            positions = []
            weights = []
            
            for i, pose in enumerate(recent):
                if jt in pose.joints:
                    positions.append(pose.joints[jt].position)
                    # More recent = higher weight
                    weights.append(i + 1)
            
            if positions:
                weights = np.array(weights, dtype=np.float32)
                weights /= weights.sum()
                
                smoothed_pos = np.average(positions, axis=0, weights=weights)
                
                smoothed_joints[jt] = Joint(
                    position=smoothed_pos,
                    confidence=current_pose.joints[jt].confidence,
                    joint_type=jt
                )
            else:
                smoothed_joints[jt] = current_pose.joints[jt]
        
        return Pose3D(
            timestamp=current_pose.timestamp,
            joints=smoothed_joints,
            person_id=current_pose.person_id,
            confidence=current_pose.confidence
        )
    
    def _apply_bone_constraints(self, pose: Pose3D) -> Pose3D:
        """Apply bone length constraints to maintain skeleton proportions"""
        # Initialize reference bone lengths from first good pose
        if not self._reference_bone_lengths:
            for bone in STANDARD_BONES:
                length = pose.get_bone_length(bone)
                if length is not None and length > 0.01:  # Valid length
                    self._reference_bone_lengths[bone.name] = length
            return pose
        
        # Apply constraints iteratively
        constrained_joints = {jt: Joint(
            position=j.position.copy(),
            confidence=j.confidence,
            joint_type=jt
        ) for jt, j in pose.joints.items()}
        
        for _ in range(3):  # Iterations for constraint solving
            for bone in STANDARD_BONES:
                if bone.name not in self._reference_bone_lengths:
                    continue
                
                start_jt = bone.start_joint
                end_jt = bone.end_joint
                
                if start_jt not in constrained_joints or end_jt not in constrained_joints:
                    continue
                
                start = constrained_joints[start_jt].position
                end = constrained_joints[end_jt].position
                
                current_length = np.linalg.norm(end - start)
                target_length = self._reference_bone_lengths[bone.name]
                
                if current_length < 0.001:
                    continue
                
                # Calculate correction
                direction = (end - start) / current_length
                correction = (target_length - current_length) * 0.5
                
                # Apply correction (move both joints)
                constrained_joints[start_jt].position -= direction * correction * 0.5
                constrained_joints[end_jt].position += direction * correction * 0.5
        
        return Pose3D(
            timestamp=pose.timestamp,
            joints=constrained_joints,
            person_id=pose.person_id,
            confidence=pose.confidence
        )
    
    def get_latest_pose(self) -> Optional[Pose3D]:
        """Get the most recent pose"""
        if self._pose_history:
            return self._pose_history[-1]
        return None
    
    def get_pose_history(self, count: int = 10) -> List[Pose3D]:
        """Get recent pose history"""
        return self._pose_history[-count:]
    
    def reset(self):
        """Reset skeleton state"""
        self._pose_history.clear()
        self._reference_bone_lengths.clear()


def convert_mediapipe_to_3d(
    triangulated_keypoints: Dict[int, Tuple[np.ndarray, float]],
    timestamp: float = 0.0,
    person_id: int = 0
) -> Pose3D:
    """
    Convert triangulated MediaPipe keypoints to Pose3D.
    
    Args:
        triangulated_keypoints: Dict mapping MediaPipe keypoint index to (3D position, error)
        timestamp: Frame timestamp
        person_id: Person ID
        
    Returns:
        Pose3D object
    """
    joints = {}
    total_confidence = 0.0
    count = 0
    
    for mp_idx, (position, error) in triangulated_keypoints.items():
        if mp_idx in MEDIAPIPE_TO_STANDARD:
            joint_type = MEDIAPIPE_TO_STANDARD[mp_idx]
            
            # Convert error to confidence (lower error = higher confidence)
            confidence = max(0.0, 1.0 - error / 50.0)
            
            joints[joint_type] = Joint(
                position=position,
                confidence=confidence,
                joint_type=joint_type
            )
            
            total_confidence += confidence
            count += 1
    
    # Estimate missing joints (pelvis, spine, etc.)
    joints = _estimate_missing_joints(joints)
    
    avg_confidence = total_confidence / count if count > 0 else 0.0
    
    return Pose3D(
        timestamp=timestamp,
        joints=joints,
        person_id=person_id,
        confidence=avg_confidence
    )


def _estimate_missing_joints(joints: Dict[JointType, Joint]) -> Dict[JointType, Joint]:
    """Estimate missing core joints from available joints"""
    
    # Estimate pelvis from hips
    if JointType.PELVIS not in joints:
        left_hip = joints.get(JointType.LEFT_HIP)
        right_hip = joints.get(JointType.RIGHT_HIP)
        
        if left_hip and right_hip:
            pelvis_pos = (left_hip.position + right_hip.position) / 2
            joints[JointType.PELVIS] = Joint(
                position=pelvis_pos,
                confidence=(left_hip.confidence + right_hip.confidence) / 2,
                joint_type=JointType.PELVIS
            )
    
    # Estimate spine from pelvis and shoulders
    if JointType.SPINE not in joints:
        pelvis = joints.get(JointType.PELVIS)
        left_shoulder = joints.get(JointType.LEFT_SHOULDER)
        right_shoulder = joints.get(JointType.RIGHT_SHOULDER)
        
        if pelvis and left_shoulder and right_shoulder:
            shoulder_center = (left_shoulder.position + right_shoulder.position) / 2
            spine_pos = pelvis.position + (shoulder_center - pelvis.position) * 0.33
            
            joints[JointType.SPINE] = Joint(
                position=spine_pos,
                confidence=0.8,
                joint_type=JointType.SPINE
            )
    
    # Estimate neck from shoulders and head
    if JointType.NECK not in joints:
        left_shoulder = joints.get(JointType.LEFT_SHOULDER)
        right_shoulder = joints.get(JointType.RIGHT_SHOULDER)
        head = joints.get(JointType.HEAD)
        
        if left_shoulder and right_shoulder:
            shoulder_center = (left_shoulder.position + right_shoulder.position) / 2
            
            if head:
                neck_pos = shoulder_center + (head.position - shoulder_center) * 0.3
            else:
                neck_pos = shoulder_center + np.array([0, 0.1, 0])
            
            joints[JointType.NECK] = Joint(
                position=neck_pos,
                confidence=0.8,
                joint_type=JointType.NECK
            )
    
    return joints

