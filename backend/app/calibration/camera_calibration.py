"""
Camera calibration using ChArUco boards
"""
import numpy as np
import cv2
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from pathlib import Path
import json
import logging

logger = logging.getLogger(__name__)


@dataclass
class CalibrationResult:
    """Result of camera calibration"""
    camera_id: str
    intrinsic: np.ndarray  # 3x3 camera matrix
    distortion: np.ndarray  # Distortion coefficients
    rotation: np.ndarray  # 3x3 rotation matrix
    translation: np.ndarray  # 3x1 translation vector
    image_size: Tuple[int, int]
    reprojection_error: float
    
    def to_dict(self) -> Dict:
        return {
            "camera_id": self.camera_id,
            "intrinsic": self.intrinsic.tolist(),
            "distortion": self.distortion.tolist(),
            "rotation": self.rotation.tolist(),
            "translation": self.translation.tolist(),
            "image_size": list(self.image_size),
            "reprojection_error": self.reprojection_error
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'CalibrationResult':
        return cls(
            camera_id=data["camera_id"],
            intrinsic=np.array(data["intrinsic"]),
            distortion=np.array(data["distortion"]),
            rotation=np.array(data["rotation"]),
            translation=np.array(data["translation"]),
            image_size=tuple(data["image_size"]),
            reprojection_error=data["reprojection_error"]
        )


class CameraCalibrator:
    """
    Camera calibration using ChArUco board for accurate intrinsic
    and extrinsic parameter estimation.
    """
    
    def __init__(
        self,
        board_size: Tuple[int, int] = (7, 5),  # Checkerboard corners
        square_size: float = 0.04,  # meters
        marker_size: float = 0.03,  # meters
        dictionary: int = cv2.aruco.DICT_6X6_250
    ):
        """
        Initialize calibrator with ChArUco board parameters.
        
        Args:
            board_size: Number of internal corners (columns, rows)
            square_size: Size of checkerboard squares in meters
            marker_size: Size of ArUco markers in meters
            dictionary: ArUco dictionary ID
        """
        self.board_size = board_size
        self.square_size = square_size
        self.marker_size = marker_size
        
        # Create ArUco dictionary and ChArUco board
        self.aruco_dict = cv2.aruco.getPredefinedDictionary(dictionary)
        self.charuco_board = cv2.aruco.CharucoBoard(
            board_size,
            square_size,
            marker_size,
            self.aruco_dict
        )
        
        # Detector parameters
        self.detector_params = cv2.aruco.DetectorParameters()
        self.detector = cv2.aruco.ArucoDetector(self.aruco_dict, self.detector_params)
        
        # Calibration data storage
        self._all_corners: Dict[str, List] = {}
        self._all_ids: Dict[str, List] = {}
        self._image_sizes: Dict[str, Tuple[int, int]] = {}
    
    def detect_board(self, image: np.ndarray) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
        """
        Detect ChArUco board in image.
        
        Args:
            image: BGR image
            
        Returns:
            Tuple of (charuco_corners, charuco_ids) or (None, None)
        """
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Detect ArUco markers
        corners, ids, rejected = self.detector.detectMarkers(gray)
        
        if ids is None or len(ids) < 4:
            return None, None
        
        # Interpolate ChArUco corners
        ret, charuco_corners, charuco_ids = cv2.aruco.interpolateCornersCharuco(
            corners, ids, gray, self.charuco_board
        )
        
        if ret < 4:
            return None, None
        
        return charuco_corners, charuco_ids
    
    def add_calibration_image(
        self, 
        camera_id: str, 
        image: np.ndarray
    ) -> bool:
        """
        Add a calibration image for a camera.
        
        Args:
            camera_id: Camera identifier
            image: BGR calibration image
            
        Returns:
            True if board was detected and added
        """
        charuco_corners, charuco_ids = self.detect_board(image)
        
        if charuco_corners is None:
            logger.warning(f"No board detected in image for camera {camera_id}")
            return False
        
        # Initialize storage if needed
        if camera_id not in self._all_corners:
            self._all_corners[camera_id] = []
            self._all_ids[camera_id] = []
            self._image_sizes[camera_id] = (image.shape[1], image.shape[0])
        
        self._all_corners[camera_id].append(charuco_corners)
        self._all_ids[camera_id].append(charuco_ids)
        
        logger.info(f"Added calibration image for {camera_id}: {len(charuco_ids)} corners")
        return True
    
    def calibrate_intrinsic(
        self, 
        camera_id: str,
        flags: int = 0
    ) -> Optional[CalibrationResult]:
        """
        Calibrate intrinsic parameters for a single camera.
        
        Args:
            camera_id: Camera identifier
            flags: OpenCV calibration flags
            
        Returns:
            CalibrationResult or None if insufficient data
        """
        if camera_id not in self._all_corners:
            logger.error(f"No calibration data for camera {camera_id}")
            return None
        
        corners = self._all_corners[camera_id]
        ids = self._all_ids[camera_id]
        image_size = self._image_sizes[camera_id]
        
        if len(corners) < 5:
            logger.error(f"Need at least 5 images for calibration, got {len(corners)}")
            return None
        
        # Calibrate
        ret, camera_matrix, dist_coeffs, rvecs, tvecs = cv2.aruco.calibrateCameraCharuco(
            corners, ids, self.charuco_board, image_size, None, None, flags=flags
        )
        
        if not ret:
            logger.error(f"Calibration failed for camera {camera_id}")
            return None
        
        logger.info(f"Camera {camera_id} calibrated with reprojection error: {ret:.4f}")
        
        return CalibrationResult(
            camera_id=camera_id,
            intrinsic=camera_matrix,
            distortion=dist_coeffs.flatten(),
            rotation=np.eye(3),  # Identity for single camera
            translation=np.zeros(3),
            image_size=image_size,
            reprojection_error=ret
        )
    
    def calibrate_extrinsic(
        self,
        camera_id: str,
        intrinsic: np.ndarray,
        distortion: np.ndarray,
        reference_image: np.ndarray
    ) -> Optional[CalibrationResult]:
        """
        Calibrate extrinsic parameters (pose) relative to a reference board position.
        
        Args:
            camera_id: Camera identifier
            intrinsic: 3x3 camera matrix
            distortion: Distortion coefficients
            reference_image: Image with board at reference position
            
        Returns:
            CalibrationResult with extrinsic parameters
        """
        charuco_corners, charuco_ids = self.detect_board(reference_image)
        
        if charuco_corners is None:
            logger.error(f"Cannot detect board in reference image for {camera_id}")
            return None
        
        # Estimate pose
        ret, rvec, tvec = cv2.aruco.estimatePoseCharucoBoard(
            charuco_corners, charuco_ids, self.charuco_board,
            intrinsic, distortion, None, None
        )
        
        if not ret:
            logger.error(f"Failed to estimate pose for camera {camera_id}")
            return None
        
        # Convert rotation vector to matrix
        rotation_matrix, _ = cv2.Rodrigues(rvec)
        
        return CalibrationResult(
            camera_id=camera_id,
            intrinsic=intrinsic,
            distortion=distortion,
            rotation=rotation_matrix,
            translation=tvec.flatten(),
            image_size=self._image_sizes.get(camera_id, (1920, 1080)),
            reprojection_error=0.0  # Not calculated here
        )
    
    def calibrate_stereo(
        self,
        camera1_result: CalibrationResult,
        camera2_result: CalibrationResult,
        images1: List[np.ndarray],
        images2: List[np.ndarray]
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Calibrate stereo pair to get relative transformation.
        
        Args:
            camera1_result: Calibration for first camera
            camera2_result: Calibration for second camera
            images1: List of images from camera 1
            images2: List of images from camera 2
            
        Returns:
            Tuple of (R, T) - rotation and translation from cam1 to cam2
        """
        # Collect matching point pairs
        obj_points = []
        img_points1 = []
        img_points2 = []
        
        for img1, img2 in zip(images1, images2):
            corners1, ids1 = self.detect_board(img1)
            corners2, ids2 = self.detect_board(img2)
            
            if corners1 is None or corners2 is None:
                continue
            
            # Find common IDs
            common_ids = set(ids1.flatten()) & set(ids2.flatten())
            
            if len(common_ids) < 6:
                continue
            
            # Get corresponding points
            for cid in common_ids:
                idx1 = np.where(ids1.flatten() == cid)[0][0]
                idx2 = np.where(ids2.flatten() == cid)[0][0]
                
                img_points1.append(corners1[idx1])
                img_points2.append(corners2[idx2])
                
                # Get object point from board
                obj_pt = self.charuco_board.getChessboardCorners()[cid]
                obj_points.append(obj_pt)
        
        if len(obj_points) < 10:
            logger.error("Insufficient matching points for stereo calibration")
            return np.eye(3), np.zeros(3)
        
        obj_points = np.array(obj_points, dtype=np.float32).reshape(-1, 1, 3)
        img_points1 = np.array(img_points1, dtype=np.float32).reshape(-1, 1, 2)
        img_points2 = np.array(img_points2, dtype=np.float32).reshape(-1, 1, 2)
        
        # Stereo calibration
        ret, _, _, _, _, R, T, E, F = cv2.stereoCalibrate(
            [obj_points],
            [img_points1],
            [img_points2],
            camera1_result.intrinsic,
            camera1_result.distortion,
            camera2_result.intrinsic,
            camera2_result.distortion,
            camera1_result.image_size,
            flags=cv2.CALIB_FIX_INTRINSIC
        )
        
        logger.info(f"Stereo calibration error: {ret:.4f}")
        
        return R, T.flatten()
    
    def draw_detected_board(
        self, 
        image: np.ndarray, 
        charuco_corners: np.ndarray,
        charuco_ids: np.ndarray
    ) -> np.ndarray:
        """Draw detected board on image for visualization"""
        result = image.copy()
        cv2.aruco.drawDetectedCornersCharuco(result, charuco_corners, charuco_ids)
        return result
    
    def generate_board_image(self, size: Tuple[int, int] = (800, 600)) -> np.ndarray:
        """Generate a printable ChArUco board image"""
        return self.charuco_board.generateImage(size)
    
    def save_calibration(self, results: List[CalibrationResult], filepath: str):
        """Save calibration results to JSON file"""
        data = {
            "cameras": [r.to_dict() for r in results],
            "board_config": {
                "board_size": self.board_size,
                "square_size": self.square_size,
                "marker_size": self.marker_size
            }
        }
        
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        
        logger.info(f"Saved calibration to {filepath}")
    
    def load_calibration(self, filepath: str) -> List[CalibrationResult]:
        """Load calibration results from JSON file"""
        with open(filepath, 'r') as f:
            data = json.load(f)
        
        results = [CalibrationResult.from_dict(cam) for cam in data["cameras"]]
        
        logger.info(f"Loaded calibration for {len(results)} cameras")
        return results
    
    def clear_data(self, camera_id: Optional[str] = None):
        """Clear calibration data"""
        if camera_id:
            self._all_corners.pop(camera_id, None)
            self._all_ids.pop(camera_id, None)
            self._image_sizes.pop(camera_id, None)
        else:
            self._all_corners.clear()
            self._all_ids.clear()
            self._image_sizes.clear()

