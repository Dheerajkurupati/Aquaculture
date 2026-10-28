import pytest
import numpy as np
import cv2
from pathlib import Path
from aquaculture.vision.detection import detect_fish_in_image
from aquaculture.vision.counting import count_fish_in_video

SAMPLE_IMG_PATH = "data/sample/fish_images/pond_fish_sample1.jpg"

def test_detect_fish_in_sample_image():
    # Verify sample image exists
    assert Path(SAMPLE_IMG_PATH).exists(), "Sample fish image must exist for testing"

    # Run detection with standard threshold
    res = detect_fish_in_image(SAMPLE_IMG_PATH, confidence_threshold=0.25)
    assert res.get("success") is True
    assert res["fish_count"] > 0, "Should detect at least 1 fish in sample image"
    assert "detections" in res
    assert "annotated_image_bgr" in res
    assert isinstance(res["annotated_image_bgr"], np.ndarray)

    # Check detection structure
    first_det = res["detections"][0]
    assert "bbox" in first_det
    assert len(first_det["bbox"]) == 4
    assert first_det["confidence"] >= 0.25
    assert first_det["label"] == "fish" or first_det["class_id"] >= 0

def test_detect_fish_threshold_filtering():
    # Lower threshold should yield >= count of higher threshold
    res_low = detect_fish_in_image(SAMPLE_IMG_PATH, confidence_threshold=0.20)
    res_high = detect_fish_in_image(SAMPLE_IMG_PATH, confidence_threshold=0.85)

    assert res_low["fish_count"] >= res_high["fish_count"]

def test_detect_invalid_file_handling():
    # Non-existent file
    res = detect_fish_in_image("non_existent_file.jpg")
    assert "error" in res
    assert res["fish_count"] == 0

    # Unsupported extension
    res = detect_fish_in_image("requirements.txt")
    assert "error" in res

def test_synthetic_video_counting(tmp_path):
    # Create a small synthetic video with 30 frames to test video sampling and peak counting
    video_file = tmp_path / "test_pond_stream.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(str(video_file), fourcc, 10.0, (320, 240))

    # Write 30 frames
    for i in range(30):
        frame = np.full((240, 320, 3), (120, 80, 50), dtype=np.uint8)  # greenish water
        out.write(frame)
    out.release()

    res = count_fish_in_video(video_file, sample_interval_frames=10)
    assert res.get("success") is True
    assert res["sampled_frames_count"] == 3
    assert "peak_simultaneous_count" in res
    assert "methodology_and_limitations" in res
