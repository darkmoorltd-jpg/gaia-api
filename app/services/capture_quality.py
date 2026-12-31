"""View-specific capture quality metrics shared by single and multi-image diagnosis."""
from typing import Optional

import numpy as np
from PIL import Image, ImageFilter

CAPTURE_QUALITY_REQUIREMENTS = {
    "ear_husk_intact": {"organ": "ear", "min_pixels": 400, "min_sharpness": 35},
    "ear_husk_opened": {"organ": "ear", "min_pixels": 400, "min_sharpness": 40},
    "ear_kernel_closeup": {"organ": "ear", "min_pixels": 400, "min_sharpness": 45},
    "ear_base": {"organ": "ear", "min_pixels": 350, "min_sharpness": 35},
    "ear_tip": {"organ": "ear", "min_pixels": 350, "min_sharpness": 40},
    "tassel_full": {"organ": "tassel", "min_pixels": 400, "min_sharpness": 35},
    "tassel_closeup": {"organ": "tassel", "min_pixels": 400, "min_sharpness": 45},
    "upper_blade": {"organ": "leaf", "min_pixels": 350, "min_sharpness": 35},
    "underside_shade": {"organ": "leaf", "min_pixels": 350, "min_sharpness": 40},
    "whole_plant": {"organ": "whole_plant", "min_pixels": 400, "min_sharpness": 25},
    "lower_stalk_external": {"organ": "stalk", "min_pixels": 350, "min_sharpness": 35},
    "stalk_split": {"organ": "stalk", "min_pixels": 400, "min_sharpness": 45},
    "root_crown": {"organ": "root", "min_pixels": 350, "min_sharpness": 35},
    "root_washed": {"organ": "root", "min_pixels": 400, "min_sharpness": 40},
}


def compute_quality(img: Image.Image, view_tag: Optional[str] = None) -> dict:
    work = img.copy()
    work.thumbnail((512, 512))
    gray = work.convert("L")
    arr = np.array(gray, dtype=np.float32)
    edge_arr = np.array(gray.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    sharpness = float(edge_arr.var())
    mean = float(arr.mean())
    std = float(arr.std())
    width, height = img.size
    selected_view = view_tag or "upper_blade"
    profile = CAPTURE_QUALITY_REQUIREMENTS.get(selected_view, CAPTURE_QUALITY_REQUIREMENTS["upper_blade"])
    issues = []
    if sharpness < profile["min_sharpness"]:
        issues.append(f"Image is too soft for {profile['organ']} capture (sharpness {sharpness:.1f}; minimum {profile['min_sharpness']})")
    if mean < 25:
        issues.append("Image is too dark")
    elif mean > 235:
        issues.append("Image is overexposed")
    if min(width, height) < profile["min_pixels"]:
        issues.append(f"Image resolution too low for {profile['organ']} view ({width}x{height}; minimum short edge {profile['min_pixels']}px)")
    if std < 12:
        issues.append("Image has very low visual contrast; move the subject against a contrasting background")
    return {
        "ok": not issues, "view_tag": selected_view, "organ": profile["organ"],
        "requirements": profile, "sharpness": round(sharpness, 1),
        "exposure_mean": round(mean, 1), "exposure_std": round(std, 1),
        "width": width, "height": height, "issues": issues,
        "reason": issues[0] if issues else None,
        "limitations": ["Quality metrics assess focus, exposure, contrast and resolution only; they do not verify that the selected plant organ is actually present."],
    }
