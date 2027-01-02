from datetime import datetime, timedelta, timezone

from app.services.weedid_vision import (
    _eligible_chemical_products,
    _extract_json,
    _product_scope_matches,
    _registered_products,
)


def fresh():
    return datetime.now(timezone.utc).isoformat()


def product(**overrides):
    base = {
        "id": "reg-1",
        "country_code": "NG",
        "authority_name": "NAFDAC",
        "registration_number": "A1-2027",
        "product_name": "Registered Example",
        "active_ingredient": "Example active",
        "registration_status": "active",
        "approved_crops": ["maize"],
        "target_weeds": ["imperata_cylindrica"],
        "approved_growth_stages": ["vegetative"],
        "label_source_url": "https://regulator.example/label",
        "source_record_url": "https://regulator.example/product",
        "verified_at": fresh(),
        "expiry_date": (datetime.now(timezone.utc) + timedelta(days=365)).date().isoformat(),
    }
    return {**base, **overrides}


def crop():
    return {"scientific_name": "Zea mays", "common_names": ["maize"], "crop_key": "maize"}


def weed():
    return {
        "id": "weed-1",
        "scientific_name": "Imperata cylindrica",
        "common_names": ["spear grass"],
        "weed_key": "imperata_cylindrica",
    }


def test_registered_products_requires_country_status_registration_label_and_recent_verification():
    records = [
        product(),
        product(id="old", registration_number="OLD", verified_at="2025-01-01"),
        product(id="suspended", registration_status="suspended"),
        product(id="foreign", country_code="GH"),
        product(id="no-label", label_source_url=None),
        product(id="no-expiry", registration_number="NO-EXPIRY", expiry_date=None),
    ]
    valid = _registered_products(records, "NG")
    assert [row["id"] for row in valid] == ["reg-1"]


def test_crop_and_weed_label_scope_uses_canonical_taxonomy():
    assert _product_scope_matches(product(), crop(), weed())
    assert not _product_scope_matches(product(approved_crops=["tomato"]), crop(), weed())
    assert not _product_scope_matches(product(target_weeds=["striga_hermonthica"]), crop(), weed())


def test_banned_ingredient_is_never_returned_even_if_registered_record_exists():
    registered, in_stock, status = _eligible_chemical_products(
        registration_records=[product(active_ingredient="Atrazine")],
        availability_records=[],
        restrictions=[{"active_ingredient": "atrazine", "restriction_status": "banned"}],
        crop_species=crop(),
        weed_candidate=weed(),
        growth_stage="vegetative",
        country_code="NG",
        state_name="Kaduna",
        lga_name="Zaria",
    )
    assert registered == []
    assert in_stock == []
    assert status == "no_verified_registered_product"


def test_banned_ingredient_aliases_are_blocked():
    registered, in_stock, status = _eligible_chemical_products(
        registration_records=[product(active_ingredient="Paraquat dichloride 276 g/L")],
        availability_records=[],
        restrictions=[{"active_ingredient": "Paraquat", "restriction_status": "banned"}],
        crop_species=crop(),
        weed_candidate=weed(),
        growth_stage="vegetative",
        country_code="NG",
        state_name="Kaduna",
        lga_name="Zaria",
    )
    assert registered == []
    assert in_stock == []
    assert status == "no_verified_registered_product"


def test_only_fresh_in_stock_records_for_exact_lga_are_returned():
    records = [product()]
    stocks = [
        {"registration_id": "reg-1", "state_name": "Kaduna", "lga_name": "Zaria",
         "supplier_name": "Verified Agro Dealer", "availability_status": "in_stock",
         "checked_at": fresh()},
        {"registration_id": "reg-1", "state_name": "Kaduna", "lga_name": "Sabon Gari",
         "supplier_name": "Other LGA", "availability_status": "in_stock",
         "checked_at": fresh()},
    ]
    registered, in_stock, status = _eligible_chemical_products(
        registration_records=records,
        availability_records=stocks,
        restrictions=[],
        crop_species=crop(),
        weed_candidate=weed(),
        growth_stage="vegetative",
        country_code="NG",
        state_name="Kaduna",
        lga_name="Zaria",
    )
    assert len(registered) == 1
    assert len(in_stock) == 1
    assert in_stock[0]["supplier_name"] == "Verified Agro Dealer"
    assert status == "verified_options_available"


def test_stale_or_other_lga_stock_is_not_claimed_available():
    old = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    registered, in_stock, status = _eligible_chemical_products(
        registration_records=[product()],
        availability_records=[{
            "registration_id": "reg-1", "state_name": "Kaduna", "lga_name": "Sabon Gari",
            "supplier_name": "Old record", "availability_status": "in_stock", "checked_at": old,
        }],
        restrictions=[],
        crop_species=crop(),
        weed_candidate=weed(),
        growth_stage="vegetative",
        country_code="NG",
        state_name="Kaduna",
        lga_name="Zaria",
    )
    assert len(registered) == 1
    assert in_stock == []
    assert status == "registered_but_stock_unverified"


def test_growth_stage_must_be_explicitly_covered_by_label():
    registered, in_stock, status = _eligible_chemical_products(
        registration_records=[product(approved_growth_stages=["seedling"])],
        availability_records=[],
        restrictions=[],
        crop_species=crop(),
        weed_candidate=weed(),
        growth_stage="vegetative",
        country_code="NG",
        state_name="Kaduna",
        lga_name="Zaria",
    )
    assert registered == []
    assert in_stock == []
    assert status == "no_verified_registered_product"


def test_extract_json_accepts_json_object_and_rejects_other_content():
    assert _extract_json('{"identification_status":"uncertain"}') == {
        "identification_status": "uncertain"
    }
    assert _extract_json("not json") is None


def test_analysis_rejects_rag_only_identity_and_never_trusts_model_chemicals(monkeypatch):
    import json
    import app.services.weedid_vision as vision

    class Response:
        status_code = 200
        def json(self):
            return {"choices": [{"message": {"content": json.dumps({
                "top_species_id": "rag-only",
                "top_species_label": "hallucinated label",
                "identification_status": "confident",
                "growth_stage_assessment": {"stage": "vegetative", "confidence": 90},
                "chemical_recommendations": [{"product_name": "made up"}],
            })}}]}

    monkeypatch.setattr(vision.requests, "post", lambda *args, **kwargs: Response())
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    result = vision.analyze_weed_image(
        image_bytes=b"mock-image",
        plantnet_raw={"results": [{"species": {"scientificNameWithoutAuthor": "Species A"}, "score": .9}]},
        rag_bundle=[{"species_id": "rag-only"}],
        crop_species=crop(), region_code="NG-KD", country_code="NG", growth_stage="vegetative",
        pesticide_registration_records=[], pesticide_availability_records=[], pesticide_restrictions=[],
        weed_candidates=[{"id": "plantnet-id", "scientific_name": "Species A", "common_names": ["species a"]}],
        state_name="Kaduna", lga_name="Zaria",
    )
    assert result["top_species_id"] is None
    assert result["top_species_label"] is None
    assert result["identification_status"] == "insufficient_data"
    assert result["chemical_recommendations"] == []
    assert result["chemical_status"] == "registry_data_unavailable"


def test_no_weed_detected_is_preserved_and_visual_taxonomy_is_sanitized(monkeypatch):
    import json
    import app.services.weedid_vision as vision

    class Response:
        status_code = 200
        def json(self):
            return {"choices": [{"message": {"content": json.dumps({
                "top_species_id": None,
                "identification_status": "no_weed_detected",
                "confidence": 140,
                "leaf_morphology": {"class": "purple-spotted", "description": "visual", "visual_evidence": "not a list"},
                "growth_stage_assessment": {"stage": "adult-tree", "confidence": 140, "visual_evidence": ["visible flowering"]},
            })}}]}

    monkeypatch.setattr(vision.requests, "post", lambda *args, **kwargs: Response())
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    result = vision.analyze_weed_image(
        image_bytes=b"mock-image",
        plantnet_raw={"results": [{"species": {"scientificNameWithoutAuthor": "Species A"}, "score": .9}]},
        rag_bundle=[], crop_species=crop(), region_code="NG-KD", country_code="NG", growth_stage=None,
        pesticide_registration_records=[], pesticide_availability_records=[], pesticide_restrictions=[],
        weed_candidates=[{"id": "plantnet-id", "scientific_name": "Species A", "common_names": ["species a"]}],
        state_name="Kaduna", lga_name="Zaria",
    )
    assert result["identification_status"] == "no_weed_detected"
    assert result["top_species_id"] is None
    assert result["confidence"] == 100
    assert result["leaf_morphology"]["class"] == "uncertain"
    assert result["leaf_morphology"]["visual_evidence"] == []
    assert result["growth_stage_assessment"]["stage"] == "uncertain"
    assert result["growth_stage_assessment"]["confidence"] == 100
