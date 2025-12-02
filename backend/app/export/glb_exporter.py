"""
GLB/GLTF exporter for 3D skeleton visualization
"""
import numpy as np
import json
import struct
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import logging

from .base_exporter import BaseExporter, MotionData

logger = logging.getLogger(__name__)


class GLBExporter(BaseExporter):
    """
    Export skeleton and motion data to GLB (binary GLTF) format.
    
    GLB is widely supported by:
    - Web browsers (Three.js, Babylon.js)
    - Blender
    - Unity
    - Unreal Engine
    - AR/VR applications
    """
    
    GLTF_VERSION = "2.0"
    
    def __init__(self, output_dir: str = "exports", scale: float = 1.0):
        """
        Initialize GLB exporter.
        
        Args:
            output_dir: Output directory
            scale: Scale factor for the model
        """
        super().__init__(output_dir)
        self.scale = scale
    
    @property
    def file_extension(self) -> str:
        return "glb"
    
    def export(self, motion_data: MotionData, filename: str) -> Path:
        """Export motion data to GLB file"""
        output_path = self._get_output_path(filename)
        
        # Build GLTF structure
        gltf = self._build_gltf(motion_data)
        
        # Serialize to GLB
        self._write_glb(output_path, gltf)
        
        logger.info(f"Exported GLB to {output_path}")
        return output_path
    
    def _build_gltf(self, motion_data: MotionData) -> Dict:
        """Build the GLTF JSON structure"""
        gltf = {
            "asset": {
                "version": self.GLTF_VERSION,
                "generator": "IMCT MoCap System"
            },
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [],
            "meshes": [],
            "accessors": [],
            "bufferViews": [],
            "buffers": [],
            "animations": []
        }
        
        # Build skeleton nodes
        root_idx = motion_data.joint_parents.index(-1) if -1 in motion_data.joint_parents else 0
        
        # Create nodes for each joint
        for i, name in enumerate(motion_data.joint_names):
            node = {
                "name": name,
                "translation": (motion_data.joint_offsets[i] * self.scale).tolist()
            }
            
            # Find children
            children = [
                j for j, parent in enumerate(motion_data.joint_parents)
                if parent == i
            ]
            if children:
                node["children"] = children
            
            gltf["nodes"].append(node)
        
        # Build animation if we have frames
        if motion_data.frames:
            animation = self._build_animation(motion_data, gltf)
            if animation:
                gltf["animations"].append(animation)
        
        # Build simple skeleton mesh (line primitives)
        mesh_data = self._build_skeleton_mesh(motion_data)
        if mesh_data:
            gltf["meshes"].append(mesh_data["mesh"])
            gltf["accessors"].extend(mesh_data["accessors"])
            gltf["bufferViews"].extend(mesh_data["bufferViews"])
            gltf["buffers"].append(mesh_data["buffer"])
            
            # Add mesh to root node
            gltf["nodes"][root_idx]["mesh"] = 0
        
        return gltf
    
    def _build_animation(self, motion_data: MotionData, gltf: Dict) -> Optional[Dict]:
        """Build animation data"""
        if not motion_data.frames:
            return None
        
        animation = {
            "name": motion_data.name,
            "channels": [],
            "samplers": []
        }
        
        # Time stamps
        times = np.array([f.timestamp for f in motion_data.frames], dtype=np.float32)
        times = times - times[0]  # Start at 0
        
        # For each joint, create translation/rotation channels
        root_idx = motion_data.joint_parents.index(-1) if -1 in motion_data.joint_parents else 0
        
        sampler_idx = 0
        
        # Root translation animation
        translations = np.array([
            f.root_position * self.scale for f in motion_data.frames
        ], dtype=np.float32)
        
        animation["samplers"].append({
            "input": len(gltf["accessors"]),  # Time accessor
            "output": len(gltf["accessors"]) + 1,  # Translation accessor
            "interpolation": "LINEAR"
        })
        
        animation["channels"].append({
            "sampler": sampler_idx,
            "target": {
                "node": root_idx,
                "path": "translation"
            }
        })
        
        # Add accessors for time and translation
        # (In a full implementation, we'd add buffer data here)
        
        return animation
    
    def _build_skeleton_mesh(self, motion_data: MotionData) -> Optional[Dict]:
        """Build a simple line mesh for skeleton visualization"""
        if not motion_data.frames:
            return None
        
        # Use first frame for rest pose
        first_frame = motion_data.frames[0]
        positions = first_frame.positions * self.scale
        
        # Build line vertices
        vertices = []
        indices = []
        
        for i, (parent_idx) in enumerate(motion_data.joint_parents):
            if parent_idx >= 0:
                # Line from parent to child
                idx = len(vertices) // 3
                vertices.extend(positions[parent_idx].tolist())
                vertices.extend(positions[i].tolist())
                indices.extend([idx, idx + 1])
        
        if not vertices:
            return None
        
        vertices = np.array(vertices, dtype=np.float32)
        indices = np.array(indices, dtype=np.uint16)
        
        # Build buffer
        vertex_bytes = vertices.tobytes()
        index_bytes = indices.tobytes()
        
        # Pad to 4-byte boundary
        padding = (4 - len(vertex_bytes + index_bytes) % 4) % 4
        buffer_data = vertex_bytes + index_bytes + b'\x00' * padding
        
        return {
            "mesh": {
                "primitives": [{
                    "attributes": {"POSITION": 0},
                    "indices": 1,
                    "mode": 1  # LINES
                }]
            },
            "accessors": [
                {
                    "bufferView": 0,
                    "componentType": 5126,  # FLOAT
                    "count": len(vertices) // 3,
                    "type": "VEC3",
                    "min": vertices.reshape(-1, 3).min(axis=0).tolist(),
                    "max": vertices.reshape(-1, 3).max(axis=0).tolist()
                },
                {
                    "bufferView": 1,
                    "componentType": 5123,  # UNSIGNED_SHORT
                    "count": len(indices),
                    "type": "SCALAR"
                }
            ],
            "bufferViews": [
                {
                    "buffer": 0,
                    "byteOffset": 0,
                    "byteLength": len(vertex_bytes)
                },
                {
                    "buffer": 0,
                    "byteOffset": len(vertex_bytes),
                    "byteLength": len(index_bytes)
                }
            ],
            "buffer": {
                "byteLength": len(buffer_data),
                "_data": buffer_data
            }
        }
    
    def _write_glb(self, output_path: Path, gltf: Dict):
        """Write GLB binary file"""
        # Extract buffer data
        buffer_data = b''
        if gltf.get("buffers"):
            for buf in gltf["buffers"]:
                if "_data" in buf:
                    buffer_data += buf.pop("_data")
        
        # Update buffer length
        if gltf.get("buffers"):
            gltf["buffers"][0]["byteLength"] = len(buffer_data)
        
        # Serialize JSON
        json_str = json.dumps(gltf, separators=(',', ':'))
        json_bytes = json_str.encode('utf-8')
        
        # Pad JSON to 4-byte boundary
        json_padding = (4 - len(json_bytes) % 4) % 4
        json_bytes += b' ' * json_padding
        
        # Pad buffer to 4-byte boundary
        buffer_padding = (4 - len(buffer_data) % 4) % 4
        buffer_data += b'\x00' * buffer_padding
        
        # Calculate total length
        header_length = 12
        json_chunk_length = 8 + len(json_bytes)
        bin_chunk_length = 8 + len(buffer_data) if buffer_data else 0
        total_length = header_length + json_chunk_length + bin_chunk_length
        
        with open(output_path, 'wb') as f:
            # GLB Header
            f.write(b'glTF')  # Magic
            f.write(struct.pack('<I', 2))  # Version
            f.write(struct.pack('<I', total_length))
            
            # JSON Chunk
            f.write(struct.pack('<I', len(json_bytes)))
            f.write(b'JSON')
            f.write(json_bytes)
            
            # Binary Chunk
            if buffer_data:
                f.write(struct.pack('<I', len(buffer_data)))
                f.write(b'BIN\x00')
                f.write(buffer_data)
    
    def export_skeleton_only(
        self, 
        positions: np.ndarray, 
        connections: List[Tuple[int, int]],
        filename: str
    ) -> Path:
        """
        Export just a skeleton frame (no animation).
        
        Args:
            positions: (N, 3) joint positions
            connections: List of (start, end) joint index pairs
            filename: Output filename
            
        Returns:
            Path to exported file
        """
        output_path = self._get_output_path(filename)
        
        positions = positions * self.scale
        
        # Build vertices and indices
        vertices = []
        indices = []
        
        for start_idx, end_idx in connections:
            idx = len(vertices) // 3
            vertices.extend(positions[start_idx].tolist())
            vertices.extend(positions[end_idx].tolist())
            indices.extend([idx, idx + 1])
        
        # Add spheres at joint positions
        for pos in positions:
            vertices.extend(pos.tolist())
        
        vertices = np.array(vertices, dtype=np.float32)
        indices = np.array(indices, dtype=np.uint16)
        
        # Build minimal GLTF
        gltf = {
            "asset": {"version": "2.0", "generator": "IMCT MoCap"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0}],
            "meshes": [{
                "primitives": [{
                    "attributes": {"POSITION": 0},
                    "indices": 1,
                    "mode": 1
                }]
            }],
            "accessors": [
                {
                    "bufferView": 0,
                    "componentType": 5126,
                    "count": len(vertices) // 3,
                    "type": "VEC3",
                    "min": vertices.reshape(-1, 3).min(axis=0).tolist(),
                    "max": vertices.reshape(-1, 3).max(axis=0).tolist()
                },
                {
                    "bufferView": 1,
                    "componentType": 5123,
                    "count": len(indices),
                    "type": "SCALAR"
                }
            ],
            "bufferViews": [],
            "buffers": []
        }
        
        # Build buffer
        vertex_bytes = vertices.tobytes()
        index_bytes = indices.tobytes()
        buffer_data = vertex_bytes + index_bytes
        
        gltf["bufferViews"] = [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(vertex_bytes)},
            {"buffer": 0, "byteOffset": len(vertex_bytes), "byteLength": len(index_bytes)}
        ]
        gltf["buffers"] = [{"byteLength": len(buffer_data), "_data": buffer_data}]
        
        self._write_glb(output_path, gltf)
        
        return output_path

