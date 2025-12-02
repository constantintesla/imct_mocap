"""
Motion data export API routes
"""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
from pathlib import Path
import logging

from ...export.base_exporter import MotionData
from ...export.bvh_exporter import BVHExporter
from ...export.glb_exporter import GLBExporter
from ...reconstruction.skeleton import SkeletonType
from .capture import capture_session

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/export", tags=["export"])


class ExportRequest(BaseModel):
    """Request for exporting motion data"""
    name: str = "motion_capture"
    format: str = "bvh"  # bvh, glb
    fps: float = 30.0
    scale: float = 100.0  # cm for BVH


class ExportResponse(BaseModel):
    """Response with export file info"""
    filename: str
    format: str
    frame_count: int
    duration: float
    file_size: int


@router.post("/recorded", response_model=ExportResponse)
async def export_recorded(request: ExportRequest):
    """Export recorded motion data"""
    if not capture_session.recorded_poses:
        raise HTTPException(
            status_code=400,
            detail="No recorded poses available. Start recording first."
        )
    
    # Create motion data from recorded poses
    motion_data = MotionData.from_poses(
        poses=capture_session.recorded_poses,
        name=request.name,
        fps=request.fps,
        skeleton_type=SkeletonType.MEDIAPIPE_33
    )
    
    # Export based on format
    if request.format.lower() == "bvh":
        exporter = BVHExporter(scale=request.scale)
    elif request.format.lower() == "glb":
        exporter = GLBExporter(scale=1.0)
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format: {request.format}. Use 'bvh' or 'glb'."
        )
    
    # Export file
    output_path = exporter.export(motion_data, request.name)
    
    return ExportResponse(
        filename=output_path.name,
        format=request.format,
        frame_count=motion_data.num_frames,
        duration=motion_data.duration,
        file_size=output_path.stat().st_size
    )


@router.get("/download/{filename}")
async def download_export(filename: str):
    """Download an exported file"""
    # Check in exports directory
    export_path = Path("exports") / filename
    
    if not export_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"File not found: {filename}"
        )
    
    # Determine media type
    suffix = export_path.suffix.lower()
    media_types = {
        ".bvh": "application/octet-stream",
        ".glb": "model/gltf-binary",
        ".gltf": "model/gltf+json",
        ".fbx": "application/octet-stream"
    }
    
    media_type = media_types.get(suffix, "application/octet-stream")
    
    return FileResponse(
        path=export_path,
        filename=filename,
        media_type=media_type
    )


@router.get("/list")
async def list_exports():
    """List all exported files"""
    export_dir = Path("exports")
    
    if not export_dir.exists():
        return {"files": []}
    
    files = []
    for path in export_dir.iterdir():
        if path.is_file():
            files.append({
                "name": path.name,
                "size": path.stat().st_size,
                "modified": path.stat().st_mtime,
                "format": path.suffix[1:] if path.suffix else "unknown"
            })
    
    return {"files": files}


@router.delete("/{filename}")
async def delete_export(filename: str):
    """Delete an exported file"""
    export_path = Path("exports") / filename
    
    if not export_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"File not found: {filename}"
        )
    
    export_path.unlink()
    return {"message": f"Deleted {filename}"}

