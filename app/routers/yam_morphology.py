"""Read-only endpoints for GAIA's yam morphology reference."""
from fastapi import APIRouter

from app.services.yam_morphology import load_yam_morphology_reference

router = APIRouter(prefix="/yam/morphology", tags=["yam-morphology"])


@router.get("/reference")
def get_yam_morphology_reference():
    """Return the versioned field descriptor catalogue and safety boundaries."""
    return {"ok": True, "reference": load_yam_morphology_reference()}
