"""
Camera calibration API routes
"""
from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional, Tuple
from pathlib import Path
import cv2
import numpy as np
import tempfile
import logging

from ...calibration.camera_calibration import CameraCalibrator, CalibrationResult

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/calibration", tags=["calibration"])

# Global calibrator instance
calibrator = CameraCalibrator()


class BoardConfig(BaseModel):
    """ChArUco board configuration"""
    board_size: Tuple[int, int] = (7, 5)
    square_size: float = 0.04
    marker_size: float = 0.03


class CalibrationStatus(BaseModel):
    """Calibration status for a camera"""
    camera_id: str
    image_count: int
    is_calibrated: bool
    reprojection_error: Optional[float] = None


class CalibrationResultResponse(BaseModel):
    """Calibration result response"""
    camera_id: str
    image_size: Tuple[int, int]
    reprojection_error: float
    fx: float
    fy: float
    cx: float
    cy: float


@router.post("/configure-board")
async def configure_board(config: BoardConfig):
    """Configure the calibration board parameters"""
    global calibrator
    calibrator = CameraCalibrator(
        board_size=config.board_size,
        square_size=config.square_size,
        marker_size=config.marker_size
    )
    return {"message": "Board configured", "config": config.dict()}


@router.get("/board-image")
async def get_board_image():
    """Get a printable calibration board image"""
    board_image = calibrator.generate_board_image((1200, 900))
    
    # Save to temp file
    temp_path = Path(tempfile.gettempdir()) / "charuco_board.png"
    cv2.imwrite(str(temp_path), board_image)
    
    return FileResponse(
        path=temp_path,
        filename="charuco_board.png",
        media_type="image/png"
    )


@router.post("/add-image/{camera_id}")
async def add_calibration_image(camera_id: str, file: UploadFile = File(...)):
    """Add a calibration image for a camera"""
    # Read image
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if image is None:
        raise HTTPException(status_code=400, detail="Invalid image file")
    
    # Add to calibrator
    success = calibrator.add_calibration_image(camera_id, image)
    
    if not success:
        raise HTTPException(
            status_code=400,
            detail="Could not detect calibration board in image"
        )
    
    return {
        "message": "Image added",
        "camera_id": camera_id,
        "detected": True
    }


@router.post("/calibrate/{camera_id}", response_model=CalibrationResultResponse)
async def calibrate_camera(camera_id: str):
    """Run intrinsic calibration for a camera"""
    result = calibrator.calibrate_intrinsic(camera_id)
    
    if result is None:
        raise HTTPException(
            status_code=400,
            detail="Calibration failed. Need at least 5 images with detected board."
        )
    
    return CalibrationResultResponse(
        camera_id=result.camera_id,
        image_size=result.image_size,
        reprojection_error=result.reprojection_error,
        fx=result.intrinsic[0, 0],
        fy=result.intrinsic[1, 1],
        cx=result.intrinsic[0, 2],
        cy=result.intrinsic[1, 2]
    )


@router.get("/status", response_model=List[CalibrationStatus])
async def get_calibration_status():
    """Get calibration status for all cameras"""
    statuses = []
    
    for camera_id in calibrator._all_corners.keys():
        image_count = len(calibrator._all_corners[camera_id])
        statuses.append(CalibrationStatus(
            camera_id=camera_id,
            image_count=image_count,
            is_calibrated=False,  # Would need to track this
            reprojection_error=None
        ))
    
    return statuses


@router.post("/save")
async def save_calibration(filename: str = "calibration.json"):
    """Save current calibration to file"""
    # This would need to store calibration results
    calibration_dir = Path("calibration")
    calibration_dir.mkdir(exist_ok=True)
    
    filepath = calibration_dir / filename
    
    # For now, just save empty calibration
    # In full implementation, we'd track calibrated results
    calibrator.save_calibration([], str(filepath))
    
    return {"message": f"Calibration saved to {filepath}"}


@router.post("/load")
async def load_calibration(filename: str = "calibration.json"):
    """Load calibration from file"""
    filepath = Path("calibration") / filename
    
    if not filepath.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Calibration file not found: {filename}"
        )
    
    results = calibrator.load_calibration(str(filepath))
    
    return {
        "message": f"Loaded calibration for {len(results)} cameras",
        "cameras": [r.camera_id for r in results]
    }


@router.delete("/clear/{camera_id}")
async def clear_calibration_data(camera_id: str):
    """Clear calibration data for a camera"""
    calibrator.clear_data(camera_id)
    return {"message": f"Cleared calibration data for {camera_id}"}


@router.delete("/clear-all")
async def clear_all_calibration_data():
    """Clear all calibration data"""
    calibrator.clear_data()
    return {"message": "Cleared all calibration data"}

