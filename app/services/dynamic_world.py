"""Annual Dynamic World composites and parcel change summaries via Earth Engine."""
from __future__ import annotations
import json, os
from typing import Any

CLASS_NAMES = {0:"water",1:"trees",2:"grass",3:"flooded_vegetation",4:"crops",5:"shrub_and_scrub",6:"built",7:"bare",8:"snow_and_ice"}
PROBABILITY_BANDS = list(CLASS_NAMES.values())
DATASET_ID = "GOOGLE/DYNAMICWORLD/V1"

class DynamicWorldError(ValueError):
    pass

def _earth_engine():
    raw = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    project = os.getenv("GOOGLE_CLOUD_PROJECT", "")
    if not raw or not project:
        raise DynamicWorldError("Dynamic World requires GOOGLE_SERVICE_ACCOUNT_JSON and GOOGLE_CLOUD_PROJECT.")
    try:
        import ee
        key = json.loads(raw)
        credentials = ee.ServiceAccountCredentials(key["client_email"], key_data=raw)
        ee.Initialize(credentials, project=project)
        return ee
    except DynamicWorldError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Google Earth Engine initialization failed: {type(exc).__name__}") from exc

def analyse_dynamic_world_timeseries(geometry: dict[str, Any], *, start_year: int = 2020,
                                     end_year: int = 2026, confidence_threshold: float = 0.60) -> dict[str, Any]:
    if not isinstance(geometry, dict) or geometry.get("type") != "Polygon":
        raise DynamicWorldError("A GeoJSON Polygon is required.")
    if start_year < 2015 or end_year > 2026 or start_year >= end_year or end_year-start_year > 10:
        raise DynamicWorldError("Use a 2–11 year interval within 2015–2026.")
    if not 0.5 <= confidence_threshold <= 0.95:
        raise DynamicWorldError("confidence_threshold must be between 0.50 and 0.95.")
    ee = _earth_engine()
    region = ee.Geometry(geometry)
    parcel_area_m2 = region.area(maxError=1).getInfo()
    if not parcel_area_m2 or parcel_area_m2 <= 0:
        raise DynamicWorldError("Parcel area is invalid.")
    annual_images, annual = {}, {}
    for year in range(start_year, end_year + 1):
        collection = (ee.ImageCollection(DATASET_ID).filterBounds(region)
                      .filterDate(f"{year}-01-01", f"{year+1}-01-01").select(PROBABILITY_BANDS))
        scene_count = int(collection.size().getInfo())
        if scene_count == 0:
            annual[str(year)] = {"scene_count":0,"quality_status":"no_observations",
                                 "class_area_ha":None,"valid_coverage_pct":0.0}
            continue
        mean_prob = collection.mean()
        max_prob = mean_prob.reduce(ee.Reducer.max()).rename("confidence")
        label = mean_prob.toArray().arrayArgmax().arrayGet([0]).rename("label").toInt8()
        valid = max_prob.gte(confidence_threshold)
        label = label.updateMask(valid)
        pixel_area = ee.Image.pixelArea().updateMask(valid).rename("area")
        hist = label.reduceRegion(reducer=ee.Reducer.frequencyHistogram(), geometry=region,
            scale=10, maxPixels=1_000_000_000, tileScale=4).get("label").getInfo() or {}
        valid_area = pixel_area.reduceRegion(reducer=ee.Reducer.sum(), geometry=region,
            scale=10, maxPixels=1_000_000_000, tileScale=4).get("area").getInfo() or 0
        coverage = min(100.0, float(valid_area) / float(parcel_area_m2) * 100.0)
        counts = {CLASS_NAMES[int(k)]:int(v) for k,v in hist.items() if int(k) in CLASS_NAMES}
        # Use actual pixel area rather than assuming every 10 m pixel is 100 m².
        class_area_image = ee.Image.pixelArea().rename("area").addBands(label.rename("class"))
        grouped = class_area_image.reduceRegion(
            reducer=ee.Reducer.sum().group(groupField=1, groupName="class"),
            geometry=region, scale=10, maxPixels=1_000_000_000, tileScale=4
        ).get("groups").getInfo() or []
        areas = {CLASS_NAMES[int(item["class"])]: round(float(item["sum"]) / 10000.0, 4)
                 for item in grouped if int(item["class"]) in CLASS_NAMES}
        annual_images[year] = label
        annual[str(year)] = {"scene_count":scene_count,"valid_coverage_pct":round(coverage,2),
            "class_area_ha":areas if coverage >= 95 else None,
            "class_pixel_counts":counts if coverage >= 95 else None,
            "confidence_threshold":confidence_threshold,
            "quality_status":"valid" if coverage >= 95 else "partial"}
    transitions = []
    for year in range(start_year, end_year):
        before, after = annual_images.get(year), annual_images.get(year+1)
        if before is None or after is None:
            transitions.append({"from_year":year,"to_year":year+1,"quality_status":"missing_epoch","transition_pixel_counts":None})
            continue
        packed = before.multiply(10).add(after).rename("transition")
        hist = packed.reduceRegion(reducer=ee.Reducer.frequencyHistogram(),geometry=region,
            scale=10,maxPixels=1_000_000_000,tileScale=4).get("transition").getInfo() or {}
        counts, total = {}, 0
        for key,count in hist.items():
            old,new = divmod(int(float(key)),10)
            if old in CLASS_NAMES and new in CLASS_NAMES:
                counts[f"{CLASS_NAMES[old]}__to__{CLASS_NAMES[new]}"] = int(count)
                total += int(count)
        changed = sum(v for k,v in counts.items() if k.split("__to__")[0] != k.split("__to__")[1])
        transition_area_image = ee.Image.pixelArea().rename("area").addBands(packed)
        transition_groups = transition_area_image.reduceRegion(
            reducer=ee.Reducer.sum().group(groupField=1, groupName="transition"),
            geometry=region, scale=10, maxPixels=1_000_000_000, tileScale=4
        ).get("groups").getInfo() or []
        changed_area_m2 = 0.0
        for item in transition_groups:
            old_class, new_class = divmod(int(float(item["transition"])), 10)
            if old_class != new_class:
                changed_area_m2 += float(item["sum"])
        coverage = min(float(annual[str(year)].get("valid_coverage_pct",0)),
                       float(annual[str(year+1)].get("valid_coverage_pct",0)))
        transitions.append({"from_year":year,"to_year":year+1,"paired_valid_pixel_count":total,
            "changed_pixel_count":changed,"changed_pixel_percentage":round(changed/total*100,2) if total else None,
            "indicative_changed_area_ha":round(changed_area_m2/10000.0,4) if total and coverage>=95 else None,
            "transition_pixel_counts":counts if coverage>=95 else None,
            "valid_coverage_pct":round(coverage,2),
            "quality_status":"valid" if total and coverage>=95 else "partial"})
    return {"engine":"land_use","dataset":"dynamic_world","source":"Google / World Resources Institute Dynamic World V1",
        "source_collection":DATASET_ID,"spatial_resolution_m":10,"period":{"start_year":start_year,"end_year":end_year},
        "class_schema":CLASS_NAMES,"annual_summaries":annual,"annual_transitions":transitions,
        "method":"Annual mean of per-scene class probabilities; maximum mean class probability thresholded before class-area and transition summaries.",
        "limitations":["Sentinel-2-derived classification is not field-boundary truth.",
        "Model class probability is not calibrated probability of legal land conversion.",
        "Seasonal crop phenology, cloud gaps, mixed pixels and land-cover confusion can create apparent transitions.",
        "Dynamic World is not directly differenced against CGLS-LC100; cross-product transitions require a validated class crosswalk.",
        "Transitions are screening evidence only and do not establish ownership, legality, deforestation date or EUDR compliance."],
        "quality_status":"valid" if all(v.get("quality_status")=="valid" for v in annual.values()) else "partial"}
