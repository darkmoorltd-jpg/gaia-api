# ============================================================
# L5 — DEEPSEEK VISION DIFFERENTIAL ANALYSIS
# Constrained by L4 candidate pack + discriminators.
# Returns evidence FOR and AGAINST each candidate.
# ============================================================

import os
import json
import base64
import time
import re
from typing import Optional, List, Dict, Any

import requests

DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"
DEEPSEEK_VISION_MODEL = "deepseek-flash"  # deepseek-v4-pro is TEXT-ONLY — do NOT use for L5
DEEPSEEK_TIMEOUT = 45  # seconds — L5 can be slow on first image

# Cost tracking — approximate tokens (not used for actual billing, just guardrails)
L5_CALL_COUNT = 0
L5_TOTAL_TOKENS = 0


def _build_system_prompt() -> str:
    return (
        "You are GAIA, an expert plant pathologist performing DIFFERENTIAL DIAGNOSIS "
        "on a single field photograph. You will receive a SHORT LIST of candidate "
        "diagnoses from a knowledge graph, each with specific visual discriminators.\n\n"
        "RULES — follow strictly:\n"
        "1. Examine the image and evaluate EACH candidate in the provided list.\n"
        "2. NEVER introduce candidates outside the provided list.\n"
        "3. For each candidate, list specific visual evidence FOR and AGAINST it. "
        "Cite concrete visual features (color, lesion shape, distribution, vein "
        "involvement, spore masses, wilting, chlorosis pattern, etc).\n"
        "4. If there is not enough evidence to decide, say so — do NOT guess.\n"
        "5. Flag SAFETY concerns: mycotoxin risk (aflatoxin, fumonisin), "
        "notifiable/quarantine diseases, or evidence of misdiagnosis in L4.\n"
        "6. Return ONLY valid JSON matching the exact schema in the user message. "
        "No prose, no markdown fences, no commentary.\n\n"
        "Quality standards:\n"
        "- The evidence must be verifiable by a human looking at the same photo.\n"
        "- Against-evidence is mandatory — if you find none, say 'no contradicting "
        "features visible'.\n"
        "- Reasoning must reference specific image regions or features.\n"
        "- If two candidates are visually confusable, mark both and recommend "
        "the follow-up view or lab test that would separate them."
    )


def _build_user_prompt(
    crop_key: str,
    growth_stage: Optional[str],
    view_tag: Optional[str],
    region_code: Optional[str],
    candidates: List[Dict[str, Any]],
    species_anchor: Optional[Dict[str, Any]],
) -> str:
    candidate_blocks = []
    for i, c in enumerate(candidates[:8], 1):
        disc = c.get("discriminators") or {}
        for_traits = disc.get("for_traits") or []
        against_traits = disc.get("against_traits") or []
        block = (
            f"{i}. card_id={c.get('card_id')}\n"
            f"   name: {c.get('common_name')}\n"
            f"   category: {c.get('category')}"
            + (f"\n   eppo_code: {c.get('eppo_code')}" if c.get('eppo_code') else "")
            + (f"\n   causal_agent: {c.get('causal_agent')}" if c.get('causal_agent') else "")
            + (f"\n   for_traits: {json.dumps(for_traits)}" if for_traits else "")
            + (f"\n   against_traits: {json.dumps(against_traits)}" if against_traits else "")
            + (f"\n   required_views: {json.dumps(c.get('required_views', []))}" if c.get('required_views') else "")
        )
        candidate_blocks.append(block)

    anchor_line = ""
    if species_anchor:
        anchor_line = (
            f"\nSpecies anchor (Pl@ntNet): {species_anchor.get('scientific_name')} "
            f"(score {species_anchor.get('score')})\n"
        )

    schema = {
        "differential": [
            {
                "card_id": "string (must match one of the provided candidates)",
                "evidence_for": ["specific visual evidence supporting this diagnosis"],
                "evidence_against": ["specific visual evidence contradicting this diagnosis"],
                "match_score": "integer 0-100",
            }
        ],
        "best_candidate_id": "string (card_id of the top candidate based on evidence)",
        "confidence_delta": "integer -30 to +10 (adjustment to model's confidence)",
        "safety_flags": [
            {
                "type": "mycotoxin | quarantine | notifiable | misdiagnosis_risk",
                "severity": "low | medium | high",
                "message": "string",
            }
        ],
        "lab_confirmation_required": "boolean",
        "reasoning": "string — 2-4 sentences explaining the key visual evidence",
    }

    return (
        f"CROP: {crop_key}\n"
        f"GROWTH STAGE: {growth_stage or 'unknown'}\n"
        f"VIEW TAG: {view_tag or 'upper_blade'}\n"
        f"REGION: {region_code or 'unknown'}"
        f"{anchor_line}\n"
        f"CANDIDATES ({len(candidates)}):\n"
        + "\n\n".join(candidate_blocks)
        + "\n\nReturn ONLY JSON matching this exact schema:\n"
        + json.dumps(schema, indent=2)
        + "\n\nStart your JSON output with `{` and end with `}`. No other text."
    )


def _extract_json(text: str) -> Optional[dict]:
    """Extract JSON from LLM output — handles markdown fences, prose prefix, etc."""
    if not text:
        return None
    # Strip common fences
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t)
        t = re.sub(r"\s*```\s*$", "", t)
    # Try direct parse
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    # Find first { to last }
    start = t.find("{")
    end = t.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(t[start:end + 1])
        except json.JSONDecodeError:
            pass
    return None


def run_l5_differential(
    image_bytes: bytes,
    crop_key: str,
    growth_stage: Optional[str],
    view_tag: Optional[str],
    region_code: Optional[str],
    candidates: List[Dict[str, Any]],
    species_anchor: Optional[Dict[str, Any]] = None,
) -> Optional[dict]:
    """
    Run L5 DeepSeek Vision differential analysis.
    Returns None if DEEPSEEK_API_KEY is missing OR the API fails.
    Caller must handle None gracefully (fall back to L4/L6 only).
    """
    global L5_CALL_COUNT, L5_TOTAL_TOKENS

    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        return None
    if not candidates:
        return None

    # Encode image as base64 data URL — DeepSeek Vision accepts this format
    try:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        image_url = f"data:image/jpeg;base64,{b64}"
    except Exception as e:
        print(f"[l5] image encode failed: {e}", flush=True)
        return None

    # Build messages — image goes in USER message (per DeepSeek API spec)
    sys_prompt = _build_system_prompt()
    usr_prompt = _build_user_prompt(
        crop_key, growth_stage, view_tag, region_code, candidates, species_anchor
    )

    payload = {
        "model": DEEPSEEK_VISION_MODEL,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": image_url}},
                    {"type": "text", "text": usr_prompt},
                ],
            },
        ],
        "temperature": 0.2,
        "max_tokens": 2500,
        "response_format": {"type": "json_object"},  # encourage JSON (may be ignored by some models)
    }

    t0 = time.time()
    try:
        r = requests.post(
            DEEPSEEK_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=DEEPSEEK_TIMEOUT,
        )
    except requests.Timeout:
        print(f"[l5] DeepSeek timed out after {DEEPSEEK_TIMEOUT}s", flush=True)
        return None
    except Exception as e:
        print(f"[l5] DeepSeek request failed: {e}", flush=True)
        return None

    if r.status_code == 400:
        # Most common: model doesn't support image, or payload malformed
        print(f"[l5] HTTP 400 (likely wrong model or image rejected): {r.text[:200]}", flush=True)
        return None
    if r.status_code == 401:
        print(f"[l5] HTTP 401 — DEEPSEEK_API_KEY invalid", flush=True)
        return None
    if r.status_code == 429:
        print(f"[l5] HTTP 429 — rate limited", flush=True)
        return None
    if r.status_code != 200:
        print(f"[l5] HTTP {r.status_code}: {r.text[:200]}", flush=True)
        return None

    try:
        body = r.json()
    except Exception as e:
        print(f"[l5] response not JSON: {e}", flush=True)
        return None

    # Track usage
    L5_CALL_COUNT += 1
    usage = body.get("usage", {})
    L5_TOTAL_TOKENS += int(usage.get("total_tokens", 0))

    # Extract content
    try:
        content = body["choices"][0]["message"]["content"]
    except Exception:
        print(f"[l5] unexpected response shape: {str(body)[:200]}", flush=True)
        return None

    parsed = _extract_json(content)
    if parsed is None:
        print(f"[l5] could not parse JSON from: {content[:200]}", flush=True)
        return None

    # Validate — must reference at least one candidate
    candidate_ids = {c.get("card_id") for c in candidates}
    differential = parsed.get("differential") or []
    valid_differential = [
        d for d in differential if d.get("card_id") in candidate_ids
    ]
    if not valid_differential:
        print(f"[l5] no valid differential entries returned", flush=True)
        return None

    # Ensure best_candidate_id is valid
    best_id = parsed.get("best_candidate_id")
    if best_id not in candidate_ids:
        # Pick highest match_score from valid differentials
        best = max(valid_differential, key=lambda d: d.get("match_score", 0))
        best_id = best.get("card_id")
        parsed["best_candidate_id"] = best_id
        parsed["best_candidate_id_repaired"] = True

    # Attach metadata
    parsed["model"] = DEEPSEEK_VISION_MODEL
    parsed["elapsed_ms"] = int((time.time() - t0) * 1000)
    parsed["tokens"] = usage
    parsed["differential"] = valid_differential
    parsed["raw_response"] = content  # for audit log
    parsed["l4_candidate_count"] = len(candidates)

    # Safety: ensure safety_flags is a list
    if not isinstance(parsed.get("safety_flags"), list):
        parsed["safety_flags"] = []

    return parsed


def l5_stats() -> dict:
    """Return L5 usage stats for monitoring."""
    return {
        "calls": L5_CALL_COUNT,
        "total_tokens": L5_TOTAL_TOKENS,
        "model": DEEPSEEK_VISION_MODEL,
    }

def run_l5_visual_evidence(
    image_bytes: bytes,
    crop_key: str,
    growth_stage: Optional[str],
    view_tag: Optional[str],
    region_code: Optional[str],
    candidates: List[Dict[str, Any]],
    yam_species: Optional[str] = None,
) -> Optional[dict]:
    """Extract per-image observations only; this function cannot select a diagnosis."""
    global L5_CALL_COUNT, L5_TOTAL_TOKENS
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key or not candidates:
        return None
    candidate_ids = {str(c.get("card_id")) for c in candidates if c.get("card_id")}
    if not candidate_ids:
        return None
    blocks = []
    for c in candidates[:12]:
        disc = c.get("discriminators") or {}
        blocks.append({
            "card_id": c.get("card_id"),
            "name": c.get("common_name"),
            "category": c.get("category"),
            "visual_features_to_check": disc.get("for_traits") or [],
            "features_that_would_contradict": disc.get("against_traits") or [],
        })
    system = (
        "You are a visual evidence extraction assistant, NOT a diagnostic authority. "
        "Inspect only the supplied photograph. Do not diagnose, rank candidates, assign "
        "probabilities, choose a best candidate, or infer features that are not visible. "
        "For each supplied candidate, report concrete visible observations that may support "
        "or contradict its listed visual features. If the image does not show the relevant "
        "organ or the feature is unclear, return no observation and set insufficient=true. "
        "Never treat a missing view as negative evidence. Return JSON only."
    )
    user = {
        "task": "single_view_visual_evidence_extraction",
        "crop_key": crop_key,
        "declared_yam_species": yam_species if crop_key == "yam" else None,
        "species_handling": ("Farmer-declared metadata only. Do not identify, verify, or infer species from the photograph; do not apply species-specific claims unless independently supported." if crop_key == "yam" else None),
        "growth_stage": growth_stage,
        "view_tag": view_tag,
        "region_code": region_code,
        "candidates": blocks,
        "schema": {
            "observations": [{
                "card_id": "one supplied card_id",
                "evidence_for": ["observable feature, not interpretation"],
                "evidence_against": ["observable feature that contradicts a listed feature"],
                "insufficient": "boolean",
                "reason": "why this view is or is not informative"
            }]
        }
    }
    import base64
    import requests
    import time
    started = time.time()
    payload = {
        "model": DEEPSEEK_VISION_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": "data:" + ("image/png" if image_bytes.startswith(b"\x89PNG\r\n\x1a\n") else "image/webp" if image_bytes.startswith(b"RIFF") and image_bytes[8:12] == b"WEBP" else "image/jpeg") + ";base64," + base64.b64encode(image_bytes).decode("ascii")}},
                {"type": "text", "text": json.dumps(user, ensure_ascii=False)},
            ]},
        ],
        "temperature": 0,
        "max_tokens": 1800,
        "response_format": {"type": "json_object"},
    }
    try:
        response = requests.post(
            DEEPSEEK_API_URL,
            headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
            json=payload, timeout=DEEPSEEK_TIMEOUT,
        )
        response.raise_for_status()
        body = response.json()
        usage = body.get("usage", {})
        L5_CALL_COUNT += 1
        L5_TOTAL_TOKENS += int(usage.get("total_tokens", 0))
        content = body["choices"][0]["message"]["content"]
        parsed = _extract_json(content)
        if not isinstance(parsed, dict):
            return None
        valid = []
        for item in parsed.get("observations") or []:
            if not isinstance(item, dict) or item.get("card_id") not in candidate_ids:
                continue
            raw_for = item.get("evidence_for")
            raw_against = item.get("evidence_against")
            raw_for = raw_for if isinstance(raw_for, list) else []
            raw_against = raw_against if isinstance(raw_against, list) else []
            evidence_for = [str(x)[:500] for x in raw_for[:8]]
            evidence_against = [str(x)[:500] for x in raw_against[:8]]
            valid.append({
                "card_id": item["card_id"],
                "evidence_for": evidence_for,
                "evidence_against": evidence_against,
                "insufficient": bool(item.get("insufficient", False)) or not (evidence_for or evidence_against),
                "reason": str(item.get("reason") or "")[:1000],
            })
        return {
            "observations": valid,
            "model": DEEPSEEK_VISION_MODEL,
            "elapsed_ms": int((time.time() - started) * 1000),
            "tokens": usage,
            "mode": "observation_only_no_diagnosis",
        }
    except Exception as exc:
        print(f"[l5-observation] visual evidence extraction failed: {exc}", flush=True)
        return None

