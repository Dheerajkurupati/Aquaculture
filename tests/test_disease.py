import pytest
from pathlib import Path
from PIL import Image
import numpy as np
from aquaculture.vision.disease import classify_fish_health, DISEASE_CLASSES

SAMPLE_IMG_PATH = "data/sample/fish_images/pond_fish_sample1.jpg"

def test_classify_sample_image():
    assert Path(SAMPLE_IMG_PATH).exists()
    res = classify_fish_health(SAMPLE_IMG_PATH, confidence_threshold=0.30)
    assert res.get("success") is True
    assert "predicted_class" in res
    assert "class_probabilities" in res
    assert len(res["class_probabilities"]) == 4
    for cls in DISEASE_CLASSES:
        assert cls in res["class_probabilities"]
    assert "disclaimer" in res
    assert "advisory" in res

def test_classify_inconclusive_threshold():
    # If confidence threshold is 0.99, prediction should be flagged inconclusive
    res = classify_fish_health(SAMPLE_IMG_PATH, confidence_threshold=0.99)
    assert res.get("success") is True
    assert res["is_inconclusive"] is True
    assert res["predicted_class"] == "Inconclusive / Low Confidence"

def test_classify_synthetic_numpy_array():
    arr = np.full((224, 224, 3), 128, dtype=np.uint8)
    res = classify_fish_health(arr, confidence_threshold=0.10)
    assert res.get("success") is True
    assert "confidence" in res
    assert 0.0 <= res["confidence"] <= 1.0
