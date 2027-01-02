"""Evidence-gated crop/climate advisory evaluation; no unreviewed thresholds."""
from __future__ import annotations
from typing import Any
class AdvisoryInputError(ValueError):
    pass
def build_crop_climate_advisory(climate: dict[str, Any], crop_key: str, growth_stage: str,
                               profile: dict[str, Any] | None) -> dict[str, Any]:
    if climate.get("engine") != "climate" or not climate.get("monthly_records"):
        raise AdvisoryInputError("A completed GAIA Climate Intelligence result is required.")
    crop = crop_key.strip().lower()
    if not crop or not growth_stage.strip():
        raise AdvisoryInputError("crop_key and growth_stage are required.")
    annual = climate.get("annual_summaries") or {}
    context = {"period":climate.get("period") or {},
        "annual_rainfall_mm":{y:v.get("precipitation_total_mm") for y,v in annual.items()},
        "annual_mean_temperature_c":{y:v.get("mean_temperature_c") for y,v in annual.items()},
        "monthly_climatology":climate.get("monthly_climatology") or {},
        "spatial_method":climate.get("spatial_method"),"quality_status":climate.get("quality_status"),
        "source_response_sha256":climate.get("source_response_sha256")}
    def abstain(status, missing):
        return {"engine":"crop_climate_advisory","crop_key":crop,"growth_stage":growth_stage,
            "recommendation_status":status,"climate_context":context,"recommendations":[],
            "missing_evidence":missing,
            "safety_note":"Climate summaries alone do not establish crop water demand, planting suitability, fertilizer rates, disease presence or irrigation requirement."}
    if climate.get("quality_status") != "valid":
        return abstain("abstained_climate_quality_insufficient",[
            "Climate result is partial; crop-specific recommendations require a valid-quality climate series."
        ])
    if not profile or profile.get("review_status") != "approved":
        return abstain("abstained_no_approved_crop_profile",["No approved crop-region climate profile is registered."])
    if profile.get("crop_key","").lower() != crop:
        raise AdvisoryInputError("Approved crop profile does not match requested crop.")
    rules = (profile.get("growth_stages") or {}).get(growth_stage)
    if rules is None:
        return abstain("abstained_stage_not_covered",[f"Approved profile has no rules for growth stage: {growth_stage}."])
    sources = profile.get("sources") or []
    if not sources or any(not(s.get("title") and (s.get("url") or s.get("doi") or s.get("accession"))) for s in sources):
        return abstain("abstained_profile_sources_incomplete",["Profile lacks traceable source references."])
    recommendations = []
    for rule in rules:
        metric, operator, threshold = rule.get("metric"), rule.get("operator"), rule.get("threshold")
        if metric not in ("annual_rainfall_mm","annual_mean_temperature_c") or operator not in ("lt","gt") or not isinstance(threshold,(int,float)):
            continue
        for year,value in context[metric].items():
            if value is None: continue
            if (operator=="lt" and value<threshold) or (operator=="gt" and value>threshold):
                recommendations.append({"rule_id":rule.get("rule_id"),"year":year,"metric":metric,
                    "observed_value":value,"threshold":threshold,"operator":operator,"action":rule.get("action"),
                    "evidence_source_ids":rule.get("source_ids",[]),
                    "confidence":"profile_rule_triggered_not_field_verified"})
    return {"engine":"crop_climate_advisory","crop_key":crop,"growth_stage":growth_stage,
        "region_code":profile.get("region_code"),
        "recommendation_status":"recommendations_available" if recommendations else "no_rule_triggered",
        "profile_version":profile.get("profile_version"),"profile_reviewed_at":profile.get("reviewed_at"),
        "profile_sources":sources,"climate_context":context,"recommendations":recommendations,
        "safety_note":"Recommendations are conditional on the reviewed profile and gridded climate estimate; verify current field conditions, soil moisture, crop stage and local extension guidance before acting."}
