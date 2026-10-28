"""
Fish Counting and Video Analysis Module.

Performs frame-by-frame counting on images and sampled video streams.
Explicitly avoids false summation of non-unique fish across frames and provides
statistically honest, conservative population estimates.
"""

from pathlib import Path
from typing import Dict, Any, List, Optional, Union
import numpy as np
import cv2

from aquaculture.vision.detection import detect_fish_in_image
from aquaculture.config import (
    ALLOWED_VIDEO_EXTENSIONS,
    MAX_VIDEO_SIZE_MB,
    CONFIDENCE_THRESHOLD_DETECTION
)

def count_fish_in_video(
    video_path: Union[str, Path],
    sample_interval_frames: int = 15,
    max_sampled_frames: int = 100,
    confidence_threshold: float = CONFIDENCE_THRESHOLD_DETECTION
) -> Dict[str, Any]:
    """
    Analyzes an uploaded video by sampling frames at a configurable interval.
    Returns:
    - total_frames_analyzed
    - peak_simultaneous_count (maximum in any single frame - true observable lower bound)
    - mean_count_per_frame
    - frame_counts_timeline
    - best_frame_annotated_bgr (frame with peak detection)
    - methodology_and_limitations explanation
    """
    path = Path(video_path)
    if not path.exists():
        return {"error": f"Video file not found: {path}", "peak_simultaneous_count": 0}

    if path.suffix.lower() not in ALLOWED_VIDEO_EXTENSIONS:
        return {
            "error": f"Unsupported video format: {path.suffix}. Allowed formats: {ALLOWED_VIDEO_EXTENSIONS}",
            "peak_simultaneous_count": 0
        }

    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > MAX_VIDEO_SIZE_MB:
        return {
            "error": f"Video exceeds maximum allowed size of {MAX_VIDEO_SIZE_MB} MB (file size: {round(size_mb, 2)} MB).",
            "peak_simultaneous_count": 0
        }

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {"error": f"Failed to open video file (corrupted or unreadable codec): {path}", "peak_simultaneous_count": 0}

    total_video_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = round(cap.get(cv2.CAP_PROP_FPS), 2) if cap.get(cv2.CAP_PROP_FPS) > 0 else 30.0
    duration_sec = round(total_video_frames / fps, 2) if fps > 0 else 0.0

    frame_idx = 0
    sampled_indices = []
    frame_counts = []
    peak_count = 0
    best_frame_annotated = None
    best_frame_idx = 0

    while cap.isOpened() and len(sampled_indices) < max_sampled_frames:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % sample_interval_frames == 0:
            # Run detection on sampled frame
            det_res = detect_fish_in_image(frame, confidence_threshold=confidence_threshold)
            count = det_res.get("fish_count", 0)
            
            sampled_indices.append(frame_idx)
            frame_counts.append(count)

            if count > peak_count or best_frame_annotated is None:
                peak_count = count
                best_frame_annotated = det_res.get("annotated_image_bgr")
                best_frame_idx = frame_idx

        frame_idx += 1

    cap.release()

    if len(frame_counts) == 0:
        return {"error": "No valid frames could be read from video.", "peak_simultaneous_count": 0}

    mean_count = round(float(np.mean(frame_counts)), 1)
    std_count = round(float(np.std(frame_counts)), 1)

    return {
        "success": True,
        "video_path": str(path),
        "total_video_frames": total_video_frames,
        "video_fps": fps,
        "duration_seconds": duration_sec,
        "sample_interval_frames": sample_interval_frames,
        "sampled_frames_count": len(sampled_indices),
        "peak_simultaneous_count": peak_count,
        "peak_frame_number": best_frame_idx,
        "mean_count_per_frame": mean_count,
        "std_count": std_count,
        "frame_counts_timeline": frame_counts,
        "sampled_frame_indices": sampled_indices,
        "best_frame_annotated_bgr": best_frame_annotated,
        "methodology_and_limitations": (
            "SCIENTIFIC DISCLOSURE: In open-pond aquaculture video without multi-target re-identification, "
            "summing detections across sampled frames would severely overcount identical fish appearing in multiple frames. "
            "The system reports the peak simultaneous visible count as the confirmed empirical lower bound, "
            "and the sampled mean to illustrate continuous visual density."
        )
    }
