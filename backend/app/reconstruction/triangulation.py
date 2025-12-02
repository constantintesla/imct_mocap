"""
3D triangulation from multiple 2D views using camera calibration
"""
import numpy as np
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


@dataclass
class CameraParams:
    """Camera intrinsic and extrinsic parameters"""
    camera_id: str
    intrinsic: np.ndarray  # 3x3 camera matrix
    distortion: np.ndarray  # Distortion coefficients
    rotation: np.ndarray  # 3x3 rotation matrix (world to camera)
    translation: np.ndarray  # 3x1 translation vector
    image_size: Tuple[int, int]  # (width, height)
    
    @property
    def projection_matrix(self) -> np.ndarray:
        """Get 3x4 projection matrix P = K[R|t]"""
        Rt = np.hstack([self.rotation, self.translation.reshape(3, 1)])
        return self.intrinsic @ Rt
    
    @property
    def camera_center(self) -> np.ndarray:
        """Get camera center in world coordinates"""
        return -self.rotation.T @ self.translation
    
    def project_point(self, point_3d: np.ndarray) -> np.ndarray:
        """Project a 3D point to 2D image coordinates"""
        P = self.projection_matrix
        point_h = np.append(point_3d, 1)
        projected = P @ point_h
        return projected[:2] / projected[2]
    
    def undistort_point(self, point_2d: np.ndarray) -> np.ndarray:
        """Remove distortion from a 2D point"""
        import cv2
        point = point_2d.reshape(1, 1, 2).astype(np.float32)
        undistorted = cv2.undistortPoints(
            point, 
            self.intrinsic, 
            self.distortion, 
            P=self.intrinsic
        )
        return undistorted.reshape(2)


def triangulate_point(
    points_2d: List[np.ndarray],
    cameras: List[CameraParams],
    min_cameras: int = 2,
    weights: Optional[List[float]] = None
) -> Tuple[Optional[np.ndarray], float]:
    """
    Triangulate a 3D point from multiple 2D observations.
    
    Uses Direct Linear Transform (DLT) algorithm with SVD.
    Supports weighted observations for better accuracy with multiple cameras.
    
    Args:
        points_2d: List of 2D points (x, y) from each camera
        cameras: List of CameraParams for each camera
        min_cameras: Minimum number of cameras required
        weights: Optional weights for each observation (higher = more trusted)
        
    Returns:
        Tuple of (3D point, reprojection error) or (None, inf) if failed
    """
    if len(points_2d) < min_cameras or len(points_2d) != len(cameras):
        return None, float('inf')
    
    # Default weights if not provided
    if weights is None:
        weights = [1.0] * len(points_2d)
    
    # Build the linear system Ax = 0 with weights
    A = []
    
    for point_2d, camera, weight in zip(points_2d, cameras, weights):
        # Undistort point
        point = camera.undistort_point(point_2d)
        
        P = camera.projection_matrix
        x, y = point
        
        # Two equations per view, weighted
        A.append(weight * (x * P[2, :] - P[0, :]))
        A.append(weight * (y * P[2, :] - P[1, :]))
    
    A = np.array(A)
    
    # Solve using SVD
    try:
        _, _, Vt = np.linalg.svd(A)
        X = Vt[-1]
        X = X[:3] / X[3]  # Convert from homogeneous
    except np.linalg.LinAlgError:
        return None, float('inf')
    
    # Calculate weighted reprojection error
    total_error = 0.0
    total_weight = 0.0
    
    for point_2d, camera, weight in zip(points_2d, cameras, weights):
        projected = camera.project_point(X)
        error = np.linalg.norm(projected - point_2d)
        total_error += error * weight
        total_weight += weight
    
    avg_error = total_error / total_weight if total_weight > 0 else float('inf')
    
    return X, avg_error


def triangulate_point_weighted(
    points_2d: List[np.ndarray],
    cameras: List[CameraParams],
    confidences: List[float],
    min_cameras: int = 2
) -> Tuple[Optional[np.ndarray], float, float]:
    """
    Triangulate with confidence-weighted observations.
    
    More cameras with high confidence = higher quality result.
    
    Args:
        points_2d: List of 2D points from each camera
        cameras: List of CameraParams
        confidences: Detection confidence for each observation
        min_cameras: Minimum cameras required
        
    Returns:
        Tuple of (3D point, error, quality_score)
    """
    if len(points_2d) < min_cameras:
        return None, float('inf'), 0.0
    
    # Calculate weights based on confidence
    weights = [max(0.1, conf ** 2) for conf in confidences]  # Square for emphasis
    
    point, error = triangulate_point(points_2d, cameras, min_cameras, weights)
    
    if point is None:
        return None, float('inf'), 0.0
    
    # Quality score based on:
    # - Number of cameras (more = better)
    # - Average confidence
    # - Reprojection error (lower = better)
    
    num_cams_factor = min(len(cameras) / 4.0, 1.0)  # Max benefit at 4 cameras
    confidence_factor = np.mean(confidences)
    error_factor = max(0, 1.0 - error / 20.0)  # 20 pixel error = 0 quality
    
    quality = (num_cams_factor * 0.3 + confidence_factor * 0.4 + error_factor * 0.3)
    
    return point, error, quality


def triangulate_point_ransac(
    points_2d: List[np.ndarray],
    cameras: List[CameraParams],
    threshold: float = 10.0,
    max_iterations: int = 100
) -> Tuple[Optional[np.ndarray], float, List[int]]:
    """
    Robust triangulation using RANSAC to handle outlier views.
    
    Args:
        points_2d: List of 2D points from each camera
        cameras: List of CameraParams
        threshold: Reprojection error threshold (pixels)
        max_iterations: Maximum RANSAC iterations
        
    Returns:
        Tuple of (3D point, error, inlier indices)
    """
    n_views = len(points_2d)
    
    if n_views < 2:
        return None, float('inf'), []
    
    best_point = None
    best_error = float('inf')
    best_inliers = []
    
    for _ in range(max_iterations):
        # Random sample of 2 views
        indices = np.random.choice(n_views, size=min(2, n_views), replace=False)
        
        sample_points = [points_2d[i] for i in indices]
        sample_cameras = [cameras[i] for i in indices]
        
        point, _ = triangulate_point(sample_points, sample_cameras)
        
        if point is None:
            continue
        
        # Find inliers
        inliers = []
        total_error = 0.0
        
        for i, (p2d, cam) in enumerate(zip(points_2d, cameras)):
            projected = cam.project_point(point)
            error = np.linalg.norm(projected - p2d)
            
            if error < threshold:
                inliers.append(i)
                total_error += error
        
        if len(inliers) >= 2:
            avg_error = total_error / len(inliers)
            
            # Prefer more inliers, then lower error
            if len(inliers) > len(best_inliers) or \
               (len(inliers) == len(best_inliers) and avg_error < best_error):
                best_inliers = inliers
                best_error = avg_error
    
    # Refine with all inliers
    if len(best_inliers) >= 2:
        inlier_points = [points_2d[i] for i in best_inliers]
        inlier_cameras = [cameras[i] for i in best_inliers]
        best_point, best_error = triangulate_point(inlier_points, inlier_cameras)
    
    return best_point, best_error, best_inliers


class Triangulator:
    """
    Multi-camera 3D triangulation manager.
    Handles camera calibration data and provides triangulation methods.
    """
    
    def __init__(
        self,
        reprojection_threshold: float = 10.0,
        min_cameras: int = 2,
        use_ransac: bool = True
    ):
        self.reprojection_threshold = reprojection_threshold
        self.min_cameras = min_cameras
        self.use_ransac = use_ransac
        
        self._cameras: Dict[str, CameraParams] = {}
    
    def add_camera(self, params: CameraParams):
        """Add or update camera parameters"""
        self._cameras[params.camera_id] = params
        logger.info(f"Added camera calibration: {params.camera_id}")
    
    def remove_camera(self, camera_id: str):
        """Remove camera"""
        if camera_id in self._cameras:
            del self._cameras[camera_id]
    
    def load_calibration(self, filepath: str):
        """Load camera calibration from file"""
        import json
        
        with open(filepath, 'r') as f:
            data = json.load(f)
        
        for cam_data in data['cameras']:
            params = CameraParams(
                camera_id=cam_data['id'],
                intrinsic=np.array(cam_data['intrinsic']),
                distortion=np.array(cam_data['distortion']),
                rotation=np.array(cam_data['rotation']),
                translation=np.array(cam_data['translation']),
                image_size=tuple(cam_data['image_size'])
            )
            self.add_camera(params)
    
    def save_calibration(self, filepath: str):
        """Save camera calibration to file"""
        import json
        
        data = {
            'cameras': [
                {
                    'id': cam.camera_id,
                    'intrinsic': cam.intrinsic.tolist(),
                    'distortion': cam.distortion.tolist(),
                    'rotation': cam.rotation.tolist(),
                    'translation': cam.translation.tolist(),
                    'image_size': list(cam.image_size)
                }
                for cam in self._cameras.values()
            ]
        }
        
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
    
    def triangulate(
        self,
        observations: Dict[str, np.ndarray],
        confidences: Optional[Dict[str, float]] = None
    ) -> Tuple[Optional[np.ndarray], float, float]:
        """
        Triangulate a 3D point from multiple camera observations.
        
        Args:
            observations: Dict mapping camera_id to 2D point (x, y)
            confidences: Optional dict mapping camera_id to detection confidence
            
        Returns:
            Tuple of (3D point, reprojection error, quality score)
        """
        # Filter to cameras we have calibration for
        valid_cameras = []
        valid_points = []
        valid_confidences = []
        
        for cam_id, point_2d in observations.items():
            if cam_id in self._cameras:
                valid_cameras.append(self._cameras[cam_id])
                valid_points.append(point_2d)
                conf = confidences.get(cam_id, 1.0) if confidences else 1.0
                valid_confidences.append(conf)
        
        if len(valid_cameras) < self.min_cameras:
            return None, float('inf'), 0.0
        
        if self.use_ransac:
            point, error, inliers = triangulate_point_ransac(
                valid_points,
                valid_cameras,
                threshold=self.reprojection_threshold
            )
            # Quality based on inlier ratio
            quality = len(inliers) / len(valid_cameras) if valid_cameras else 0.0
        else:
            point, error, quality = triangulate_point_weighted(
                valid_points, 
                valid_cameras,
                valid_confidences,
                self.min_cameras
            )
        
        return point, error, quality
    
    def triangulate_skeleton(
        self,
        skeleton_observations: Dict[str, Dict[int, np.ndarray]],
        skeleton_confidences: Optional[Dict[str, Dict[int, float]]] = None
    ) -> Dict[int, Tuple[np.ndarray, float, float, int]]:
        """
        Triangulate all keypoints of a skeleton with quality metrics.
        
        Args:
            skeleton_observations: Dict mapping camera_id to 
                                   Dict of keypoint_id -> 2D point
            skeleton_confidences: Optional confidence scores per camera per keypoint
            
        Returns:
            Dict mapping keypoint_id to (3D point, error, quality, num_cameras)
        """
        # Collect all keypoint IDs
        all_keypoints = set()
        for obs in skeleton_observations.values():
            all_keypoints.update(obs.keys())
        
        results = {}
        
        for kp_id in all_keypoints:
            observations = {}
            confidences = {}
            
            for cam_id, keypoints in skeleton_observations.items():
                if kp_id in keypoints:
                    observations[cam_id] = keypoints[kp_id]
                    
                    # Get confidence if available
                    if skeleton_confidences and cam_id in skeleton_confidences:
                        if kp_id in skeleton_confidences[cam_id]:
                            confidences[cam_id] = skeleton_confidences[cam_id][kp_id]
            
            point, error, quality = self.triangulate(observations, confidences if confidences else None)
            
            if point is not None:
                num_cameras = len(observations)
                results[kp_id] = (point, error, quality, num_cameras)
        
        return results
    
    def get_reconstruction_quality(
        self,
        skeleton_results: Dict[int, Tuple[np.ndarray, float, float, int]]
    ) -> Dict:
        """
        Calculate overall reconstruction quality metrics.
        
        Args:
            skeleton_results: Results from triangulate_skeleton
            
        Returns:
            Dict with quality metrics
        """
        if not skeleton_results:
            return {
                "overall_quality": 0.0,
                "avg_cameras_per_joint": 0.0,
                "avg_error": float('inf'),
                "visible_joints": 0,
                "total_joints": 33,
                "joint_qualities": {}
            }
        
        errors = []
        qualities = []
        cameras_counts = []
        joint_qualities = {}
        
        for kp_id, (point, error, quality, num_cams) in skeleton_results.items():
            errors.append(error)
            qualities.append(quality)
            cameras_counts.append(num_cams)
            joint_qualities[kp_id] = {
                "quality": quality,
                "error": error,
                "cameras": num_cams
            }
        
        return {
            "overall_quality": np.mean(qualities),
            "avg_cameras_per_joint": np.mean(cameras_counts),
            "avg_error": np.mean(errors),
            "visible_joints": len(skeleton_results),
            "total_joints": 33,
            "joint_qualities": joint_qualities
        }
    
    def get_camera(self, camera_id: str) -> Optional[CameraParams]:
        """Get camera parameters by ID"""
        return self._cameras.get(camera_id)
    
    def list_cameras(self) -> List[str]:
        """List all calibrated camera IDs"""
        return list(self._cameras.keys())
    
    @property
    def num_cameras(self) -> int:
        return len(self._cameras)

