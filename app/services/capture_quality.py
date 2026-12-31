"""View-specific capture quality metrics shared by single and multi-image diagnosis."""
import os
from typing import Optional

import numpy as np
from PIL import Image, ImageFilter
from app.services.cassava_diagnostics import CASSAVA_CAPTURE_QUALITY_REQUIREMENTS
from app.services.potato_diagnostics import POTATO_CAPTURE_QUALITY_REQUIREMENTS
from app.services.sweetpotato_diagnostics import SWEETPOTATO_CAPTURE_QUALITY_REQUIREMENTS
from app.services.soybean_diagnostics import SOYBEAN_CAPTURE_QUALITY_REQUIREMENTS
from app.services.groundnut_diagnostics import GROUNDNUT_CAPTURE_QUALITY_REQUIREMENTS
from app.services.yam_diagnostics import YAM_CAPTURE_QUALITY_REQUIREMENTS
from app.services.tomato_diagnostics import TOMATO_CAPTURE_QUALITY_REQUIREMENTS
from app.services.pepper_diagnostics import PEPPER_CAPTURE_QUALITY_REQUIREMENTS
from app.services.eggplant_diagnostics import EGGPLANT_CAPTURE_QUALITY_REQUIREMENTS
from app.services.cocoa_diagnostics import CROP_CAPTURE_QUALITY_REQUIREMENTS as COCOA_CAPTURE_QUALITY_REQUIREMENTS
from app.services.millet_diagnostics import CROP_CAPTURE_QUALITY_REQUIREMENTS as MILLET_CAPTURE_QUALITY_REQUIREMENTS
from app.services.sorghum_diagnostics import CROP_CAPTURE_QUALITY_REQUIREMENTS as SORGHUM_CAPTURE_QUALITY_REQUIREMENTS

CAPTURE_QUALITY_REQUIREMENTS = {
    "ear_husk_intact": {"organ": "ear", "min_pixels": 400, "min_sharpness": 35, "max_glare_ratio": 0.12},
    "ear_husk_opened": {"organ": "ear", "min_pixels": 400, "min_sharpness": 40, "max_glare_ratio": 0.10},
    "ear_kernel_closeup": {"organ": "ear", "min_pixels": 400, "min_sharpness": 45, "max_glare_ratio": 0.08},
    "ear_base": {"organ": "ear", "min_pixels": 350, "min_sharpness": 35, "max_glare_ratio": 0.12},
    "ear_tip": {"organ": "ear", "min_pixels": 350, "min_sharpness": 40, "max_glare_ratio": 0.10},
    "tassel_full": {"organ": "tassel", "min_pixels": 400, "min_sharpness": 35, "max_glare_ratio": 0.12},
    "tassel_closeup": {"organ": "tassel", "min_pixels": 400, "min_sharpness": 45, "max_glare_ratio": 0.08},
    "upper_blade": {"organ": "leaf", "min_pixels": 350, "min_sharpness": 35, "max_glare_ratio": 0.12},
    "lower_leaf": {"organ": "leaf", "min_pixels": 350, "min_sharpness": 35, "max_glare_ratio": 0.12},
    "upper_whorl": {"organ": "leaf", "min_pixels": 350, "min_sharpness": 40, "max_glare_ratio": 0.10},
    "underside_shade": {"organ": "leaf", "min_pixels": 350, "min_sharpness": 40, "max_glare_ratio": 0.10},
    "whole_plant": {"organ": "whole_plant", "min_pixels": 400, "min_sharpness": 25, "max_glare_ratio": 0.15},
    "lower_stalk_external": {"organ": "stalk", "min_pixels": 350, "min_sharpness": 35, "max_glare_ratio": 0.12},
    "stalk_split": {"organ": "stalk", "min_pixels": 400, "min_sharpness": 45, "max_glare_ratio": 0.08},
    "root_crown": {"organ": "root", "min_pixels": 350, "min_sharpness": 35, "max_glare_ratio": 0.12},
    "root_washed": {"organ": "root", "min_pixels": 400, "min_sharpness": 40, "max_glare_ratio": 0.10},
    "rice_whole_plant":{"organ":"whole_plant","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
    "rice_upper_leaf":{"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "rice_lower_leaf":{"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "rice_leaf_upper_surface":{"organ":"leaf","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "rice_leaf_underside":{"organ":"leaf","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "rice_leaf_transmitted_light":{"organ":"leaf","min_pixels":350,"min_sharpness":45,"max_glare_ratio":0.08},
    "rice_lower_sheath_waterline":{"organ":"sheath","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "rice_flag_leaf_sheath":{"organ":"sheath","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "rice_split_stem":{"organ":"stem","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "rice_root_washed":{"organ":"root","min_pixels":400,"min_sharpness":40,"max_glare_ratio":0.10},
    "rice_panicle_full":{"organ":"panicle","min_pixels":400,"min_sharpness":35,"max_glare_ratio":0.12},
    "rice_panicle_closeup":{"organ":"panicle","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "rice_grain_closeup":{"organ":"grain","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    **CASSAVA_CAPTURE_QUALITY_REQUIREMENTS,
    **POTATO_CAPTURE_QUALITY_REQUIREMENTS,
    **SWEETPOTATO_CAPTURE_QUALITY_REQUIREMENTS,
    **SOYBEAN_CAPTURE_QUALITY_REQUIREMENTS,
    **GROUNDNUT_CAPTURE_QUALITY_REQUIREMENTS,
    **YAM_CAPTURE_QUALITY_REQUIREMENTS,
    **TOMATO_CAPTURE_QUALITY_REQUIREMENTS,
    **PEPPER_CAPTURE_QUALITY_REQUIREMENTS,
    **EGGPLANT_CAPTURE_QUALITY_REQUIREMENTS,
    **COCOA_CAPTURE_QUALITY_REQUIREMENTS,
    **MILLET_CAPTURE_QUALITY_REQUIREMENTS,
    **SORGHUM_CAPTURE_QUALITY_REQUIREMENTS,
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
    rgb = np.asarray(work.convert("RGB"), dtype=np.uint8)
    channel_spread = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2).astype(np.int16)
    glare_ratio = float(np.mean((rgb.min(axis=2) >= 245) & (channel_spread <= 18)))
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
    glare_gate_enabled = os.environ.get("CAPTURE_GLARE_GATE_ENABLED", "false").lower() == "true"
    if glare_gate_enabled and glare_ratio > profile.get("max_glare_ratio", 0.12):
        issues.append(f"Excessive glare or clipped highlights ({glare_ratio:.1%}; maximum {profile.get('max_glare_ratio', 0.12):.0%})")
    return {
        "ok": not issues, "view_tag": selected_view, "organ": profile["organ"],
        "requirements": profile, "sharpness": round(sharpness, 1),
        "exposure_mean": round(mean, 1), "exposure_std": round(std, 1),
        "glare_ratio": round(glare_ratio, 4), "glare_gate_enabled": glare_gate_enabled, "quality_matrix_version": "mz12.3-v1",
        "width": width, "height": height, "issues": issues,
        "reason": issues[0] if issues else None,
        "limitations": ["Quality metrics assess focus, exposure, contrast and resolution only; they do not verify that the selected plant organ is actually present."],
    }
