"""
BVH (BioVision Hierarchy) motion capture file exporter
"""
import numpy as np
from pathlib import Path
from typing import List, Tuple
import logging

from .base_exporter import BaseExporter, MotionData, MotionFrame

logger = logging.getLogger(__name__)


class BVHExporter(BaseExporter):
    """
    Export motion capture data to BVH format.
    
    BVH is a widely supported motion capture format used by:
    - Blender
    - Maya
    - Unity
    - Unreal Engine
    - Many other 3D applications
    """
    
    ROTATION_ORDER = "ZXY"  # Common BVH rotation order
    
    def __init__(self, output_dir: str = "exports", scale: float = 100.0):
        """
        Initialize BVH exporter.
        
        Args:
            output_dir: Output directory for exported files
            scale: Scale factor for positions (BVH typically uses cm)
        """
        super().__init__(output_dir)
        self.scale = scale
    
    @property
    def file_extension(self) -> str:
        return "bvh"
    
    def export(self, motion_data: MotionData, filename: str) -> Path:
        """Export motion data to BVH file"""
        output_path = self._get_output_path(filename)
        
        # Build BVH content
        hierarchy = self._build_hierarchy(motion_data)
        motion = self._build_motion(motion_data)
        
        content = f"HIERARCHY\n{hierarchy}MOTION\n{motion}"
        
        with open(output_path, 'w') as f:
            f.write(content)
        
        logger.info(f"Exported BVH to {output_path}")
        return output_path
    
    def _build_hierarchy(self, motion_data: MotionData) -> str:
        """Build the HIERARCHY section of BVH file"""
        lines = []
        
        # Find root joint (parent_index == -1)
        root_idx = motion_data.joint_parents.index(-1) if -1 in motion_data.joint_parents else 0
        
        # Build hierarchy recursively
        self._build_joint(
            lines, 
            motion_data, 
            root_idx, 
            indent=0, 
            is_root=True
        )
        
        return '\n'.join(lines) + '\n'
    
    def _build_joint(
        self, 
        lines: List[str], 
        motion_data: MotionData, 
        joint_idx: int,
        indent: int,
        is_root: bool = False
    ):
        """Recursively build joint hierarchy"""
        tab = '\t' * indent
        name = motion_data.joint_names[joint_idx]
        offset = motion_data.joint_offsets[joint_idx] * self.scale
        
        # Joint type
        if is_root:
            lines.append(f"{tab}ROOT {name}")
        else:
            lines.append(f"{tab}JOINT {name}")
        
        lines.append(f"{tab}{{")
        
        # Offset
        lines.append(f"{tab}\tOFFSET {offset[0]:.6f} {offset[1]:.6f} {offset[2]:.6f}")
        
        # Channels
        if is_root:
            lines.append(f"{tab}\tCHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation")
        else:
            lines.append(f"{tab}\tCHANNELS 3 Zrotation Xrotation Yrotation")
        
        # Find children
        children = [
            i for i, parent in enumerate(motion_data.joint_parents) 
            if parent == joint_idx
        ]
        
        if children:
            for child_idx in children:
                self._build_joint(lines, motion_data, child_idx, indent + 1)
        else:
            # End site for leaf joints
            lines.append(f"{tab}\tEnd Site")
            lines.append(f"{tab}\t{{")
            lines.append(f"{tab}\t\tOFFSET 0.000000 0.000000 0.000000")
            lines.append(f"{tab}\t}}")
        
        lines.append(f"{tab}}}")
    
    def _build_motion(self, motion_data: MotionData) -> str:
        """Build the MOTION section of BVH file"""
        lines = []
        
        lines.append(f"Frames: {motion_data.num_frames}")
        lines.append(f"Frame Time: {1.0 / motion_data.fps:.6f}")
        
        # Find root index
        root_idx = motion_data.joint_parents.index(-1) if -1 in motion_data.joint_parents else 0
        
        for frame in motion_data.frames:
            frame_data = self._build_frame_data(motion_data, frame, root_idx)
            lines.append(' '.join(f"{v:.6f}" for v in frame_data))
        
        return '\n'.join(lines) + '\n'
    
    def _build_frame_data(
        self, 
        motion_data: MotionData, 
        frame: MotionFrame,
        root_idx: int
    ) -> List[float]:
        """Build motion data for a single frame"""
        data = []
        
        # Process joints in hierarchy order
        def process_joint(joint_idx: int, is_root: bool = False):
            rotations = frame.rotations[joint_idx]
            
            # Convert radians to degrees
            rot_deg = np.degrees(rotations)
            
            if is_root:
                # Root has position + rotation
                pos = frame.root_position * self.scale
                data.extend([pos[0], pos[1], pos[2]])
                data.extend([rot_deg[2], rot_deg[0], rot_deg[1]])  # ZXY order
            else:
                data.extend([rot_deg[2], rot_deg[0], rot_deg[1]])  # ZXY order
            
            # Process children
            children = [
                i for i, parent in enumerate(motion_data.joint_parents)
                if parent == joint_idx
            ]
            for child_idx in children:
                process_joint(child_idx)
        
        process_joint(root_idx, is_root=True)
        
        return data
    
    def export_streaming(self, filename: str, motion_data: MotionData) -> 'BVHStreamWriter':
        """
        Start streaming export (for real-time capture).
        
        Returns a BVHStreamWriter that can write frames incrementally.
        """
        output_path = self._get_output_path(filename)
        return BVHStreamWriter(output_path, motion_data, self.scale)


class BVHStreamWriter:
    """Streaming BVH writer for real-time capture"""
    
    def __init__(self, output_path: Path, motion_data: MotionData, scale: float):
        self.output_path = output_path
        self.motion_data = motion_data
        self.scale = scale
        self.frame_count = 0
        self._file = None
        self._header_written = False
        self._temp_frames: List[str] = []
    
    def __enter__(self):
        self._file = open(self.output_path, 'w')
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
    
    def write_frame(self, frame: MotionFrame):
        """Write a single frame"""
        if not self._file:
            raise RuntimeError("Writer not opened. Use 'with' statement.")
        
        # Build frame data
        data = []
        root_idx = self.motion_data.joint_parents.index(-1) if -1 in self.motion_data.joint_parents else 0
        
        def process_joint(joint_idx: int, is_root: bool = False):
            rotations = frame.rotations[joint_idx]
            rot_deg = np.degrees(rotations)
            
            if is_root:
                pos = frame.root_position * self.scale
                data.extend([pos[0], pos[1], pos[2]])
                data.extend([rot_deg[2], rot_deg[0], rot_deg[1]])
            else:
                data.extend([rot_deg[2], rot_deg[0], rot_deg[1]])
            
            children = [
                i for i, parent in enumerate(self.motion_data.joint_parents)
                if parent == joint_idx
            ]
            for child_idx in children:
                process_joint(child_idx)
        
        process_joint(root_idx, is_root=True)
        
        self._temp_frames.append(' '.join(f"{v:.6f}" for v in data))
        self.frame_count += 1
    
    def close(self):
        """Finalize and close the file"""
        if self._file:
            # Write complete file
            exporter = BVHExporter(scale=self.scale)
            hierarchy = exporter._build_hierarchy(self.motion_data)
            
            self._file.write("HIERARCHY\n")
            self._file.write(hierarchy)
            self._file.write("MOTION\n")
            self._file.write(f"Frames: {self.frame_count}\n")
            self._file.write(f"Frame Time: {1.0 / self.motion_data.fps:.6f}\n")
            
            for frame_data in self._temp_frames:
                self._file.write(frame_data + '\n')
            
            self._file.close()
            self._file = None
            
            logger.info(f"Exported streaming BVH with {self.frame_count} frames")

