"""
Person detection module using YOLOv8
"""
import numpy as np
from dataclasses import dataclass
from typing import List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)

# Lazy imports to avoid loading heavy models at import time
_yolo_model = None


@dataclass
class Detection:
    """Detected person bounding box"""
    bbox: Tuple[float, float, float, float]  # x1, y1, x2, y2
    confidence: float
    class_id: int = 0  # 0 = person in COCO
    
    @property
    def center(self) -> Tuple[float, float]:
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)
    
    @property
    def width(self) -> float:
        return self.bbox[2] - self.bbox[0]
    
    @property
    def height(self) -> float:
        return self.bbox[3] - self.bbox[1]
    
    @property
    def area(self) -> float:
        return self.width * self.height
    
    def to_xywh(self) -> Tuple[float, float, float, float]:
        """Convert to center x, y, width, height format"""
        x1, y1, x2, y2 = self.bbox
        return (
            (x1 + x2) / 2,
            (y1 + y2) / 2,
            x2 - x1,
            y2 - y1
        )
    
    def to_tlwh(self) -> Tuple[float, float, float, float]:
        """Convert to top-left x, y, width, height format"""
        x1, y1, x2, y2 = self.bbox
        return (x1, y1, x2 - x1, y2 - y1)


class PersonDetector:
    """
    Person detection using YOLOv8.
    Only detects persons (class 0 in COCO dataset).
    """
    
    PERSON_CLASS_ID = 0  # COCO person class
    
    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence_threshold: float = 0.5,
        nms_threshold: float = 0.4,
        device: str = "cuda"
    ):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.nms_threshold = nms_threshold
        self.device = device
        self._model = None
        
    def _load_model(self):
        """Lazy load YOLO model"""
        if self._model is None:
            try:
                from ultralytics import YOLO
                self._model = YOLO(self.model_path)
                self._model.to(self.device)
                logger.info(f"Loaded YOLO model: {self.model_path} on {self.device}")
            except Exception as e:
                logger.error(f"Failed to load YOLO model: {e}")
                raise
    
    def detect(self, image: np.ndarray) -> List[Detection]:
        """
        Detect persons in an image.
        
        Args:
            image: BGR image as numpy array (H, W, C)
            
        Returns:
            List of Detection objects for each person found
        """
        self._load_model()
        
        # Run inference
        results = self._model(
            image,
            conf=self.confidence_threshold,
            iou=self.nms_threshold,
            classes=[self.PERSON_CLASS_ID],  # Only detect persons
            verbose=False
        )
        
        detections = []
        
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
                
            for i in range(len(boxes)):
                bbox = boxes.xyxy[i].cpu().numpy()
                conf = boxes.conf[i].cpu().numpy()
                cls = boxes.cls[i].cpu().numpy()
                
                detection = Detection(
                    bbox=(float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])),
                    confidence=float(conf),
                    class_id=int(cls)
                )
                detections.append(detection)
        
        return detections
    
    def detect_batch(self, images: List[np.ndarray]) -> List[List[Detection]]:
        """
        Detect persons in multiple images (batch processing).
        
        Args:
            images: List of BGR images
            
        Returns:
            List of detection lists, one per image
        """
        self._load_model()
        
        results = self._model(
            images,
            conf=self.confidence_threshold,
            iou=self.nms_threshold,
            classes=[self.PERSON_CLASS_ID],
            verbose=False
        )
        
        all_detections = []
        
        for result in results:
            detections = []
            boxes = result.boxes
            
            if boxes is not None:
                for i in range(len(boxes)):
                    bbox = boxes.xyxy[i].cpu().numpy()
                    conf = boxes.conf[i].cpu().numpy()
                    cls = boxes.cls[i].cpu().numpy()
                    
                    detection = Detection(
                        bbox=(float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])),
                        confidence=float(conf),
                        class_id=int(cls)
                    )
                    detections.append(detection)
            
            all_detections.append(detections)
        
        return all_detections
    
    def set_confidence_threshold(self, threshold: float):
        """Update confidence threshold"""
        self.confidence_threshold = max(0.0, min(1.0, threshold))
    
    def set_device(self, device: str):
        """Change device (cuda/cpu)"""
        self.device = device
        if self._model:
            self._model.to(device)


class DetectorFactory:
    """Factory for creating detection backends"""
    
    @staticmethod
    def create(
        backend: str = "yolo",
        **kwargs
    ) -> PersonDetector:
        """
        Create a person detector.
        
        Args:
            backend: Detection backend ("yolo", "detectron2")
            **kwargs: Backend-specific arguments
            
        Returns:
            PersonDetector instance
        """
        if backend == "yolo":
            return PersonDetector(**kwargs)
        elif backend == "detectron2":
            # TODO: Implement Detectron2 backend
            raise NotImplementedError("Detectron2 backend not yet implemented")
        else:
            raise ValueError(f"Unknown detection backend: {backend}")

