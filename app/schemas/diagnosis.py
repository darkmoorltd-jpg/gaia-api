from pydantic import BaseModel, ConfigDict
from typing import List, Optional


class Prediction(BaseModel):
    label: str
    confidence: float
    # L3 contextual priors — populated when region priors apply
    raw_confidence: Optional[float] = None
    prior_boost: Optional[float] = None


# Alias — L4/L5 code imports `PredictionItem`; original code uses `Prediction`.
# Both resolve to the same class so existing instantiation and new L3 dicts both work.
PredictionItem = Prediction


class DiagnosisResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    predictions: List[Prediction]
    top: Prediction
    model: str
    processingMs: int
    scansRemaining: int
    gradcam_image: Optional[str] = None
    top_class_index: int = 0
    recommendations: Optional[str] = None

    # Cascade layers — each populated independently; all optional
    species_anchor: Optional[dict] = None       # L2 Pl@ntNet
    l4_candidate_pack: Optional[dict] = None    # L4 Vector + GraphRAG
    l5_analysis: Optional[dict] = None          # L5 DeepSeek differential
    diagnostic_status: Optional[str] = None
    diagnostic_message: Optional[str] = None
    diagnostic_release_gate: Optional[dict] = None
    capture_quality: Optional[dict] = None
    recommended_capture_views: Optional[List[str]] = None
    model_provenance: Optional[dict] = None     # immutable build/artifact provenance
