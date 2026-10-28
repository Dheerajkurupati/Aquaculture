"""
Fish Object Detection Module using Lightweight YOLOv8.

Performs inference on underwater fish imagery, draws bounding boxes,
extracts confidence scores, and returns structured detection payloads.
"""

from pathlib import Path
from typing import Dict, Any, List, Optional, Union
import numpy as np
import cv2
from PIL import Image
from ultralytics import YOLO

from aquaculture.config import (
    YOLO_MODEL_PATH,
    CONFIDENCE_THRESHOLD_DETECTION,
    ALLOWED_IMAGE_EXTENSIONS,
    MAX_IMAGE_SIZE_MB
)

_cached_model = None

def get_detector_model(model_path: Optional[Path] = None) -> YOLO:
    """Loads and caches the lightweight YOLO fish detector."""
    global _cached_model
    if _cached_model is not None:
        return _cached_model

    target_path = model_path or YOLO_MODEL_PATH
    if target_path.exists():
        _cached_model = YOLO(str(target_path))
    else:
        # Fallback to base pretrained yolov8n
        _cached_model = YOLO("yolov8n.pt")
    
    return _cached_model

def detect_fish_in_image(
    image_input: Union[str, Path, np.ndarray, Image.Image],
    confidence_threshold: float = CONFIDENCE_THRESHOLD_DETECTION,
    model_path: Optional[Path] = None
) -> Dict[str, Any]:
    """
    Runs fish detection on an image input.
    Returns:
    - detections: List of dicts with bbox [x1, y1, x2, y2], confidence, label
    - fish_count: Total detections above confidence threshold
    - mean_confidence: Average detection confidence
    - annotated_image_bgr: Annotated numpy array ready for display/saving
    """
    # 1. Load image and validate
    if isinstance(image_input, (str, Path)):
        path = Path(image_input)
        if not path.exists():
            return {"error": f"Image file not found: {path}", "fish_count": 0, "detections": []}
        
        if path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
            return {
                "error": f"Unsupported image format: {path.suffix}. Allowed: {ALLOWED_IMAGE_EXTENSIONS}",
                "fish_count": 0,
                "detections": []
            }

        size_mb = path.stat().st_size / (1024 * 1024)
        if size_mb > MAX_IMAGE_SIZE_MB:
            return {
                "error": f"Image exceeds maximum upload limit of {MAX_IMAGE_SIZE_MB} MB (file size: {round(size_mb, 2)} MB).",
                "fish_count": 0,
                "detections": []
            }

        img_bgr = cv2.imread(str(path))
        if img_bgr is None:
            return {"error": f"Corrupted or unreadable image file: {path}", "fish_count": 0, "detections": []}
    elif isinstance(image_input, Image.Image):
        img_rgb = np.array(image_input)
        img_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
    elif isinstance(image_input, np.ndarray):
        img_bgr = image_input.copy()
    else:
        return {"error": "Invalid image input type", "fish_count": 0, "detections": []}

    h, w = img_bgr.shape[:2]
    model = get_detector_model(model_path)

    # 2. Run inference
    results = model.predict(source=img_bgr, conf=confidence_threshold, verbose=False)
    
    detections = []
    annotated = img_bgr.copy()
    
    if results and len(results) > 0:
        boxes = results[0].boxes
        if boxes is not None and len(boxes) > 0:
            for box in boxes:
                xyxy = box.xyxy[0].cpu().numpy()
                conf = float(box.conf[0].cpu().numpy())
                cls_id = int(box.cls[0].cpu().numpy())
                label = model.names.get(cls_id, "fish")

                x1, y1, x2, y2 = [int(v) for v in xyxy]
                # Calculate pixel length and width
                box_w = abs(x2 - x1)
                box_h = abs(y2 - y1)
                pixel_length = max(box_w, box_h)

                detections.append({
                    "bbox": [x1, y1, x2, y2],
                    "confidence": round(conf, 3),
                    "label": label,
                    "class_id": cls_id,
                    "pixel_length": pixel_length,
                    "pixel_width": min(box_w, box_h)
                })

                # Draw bounding box and label
                color = (0, 215, 255)  # Gold/Yellow
                cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                caption = f"{label} {conf:.2f}"
                cv2.putText(
                    annotated, caption, (x1, max(y1 - 6, 15)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA
                )

    count = len(detections)
    mean_conf = round(float(np.mean([d["confidence"] for d in detections])), 3) if count > 0 else 0.0

    return {
        "success": True,
        "fish_count": count,
        "mean_confidence": mean_conf,
        "detections": detections,
        "image_dimensions": {"width": w, "height": h},
        "confidence_threshold_used": confidence_threshold,
        "annotated_image_bgr": annotated
    }
