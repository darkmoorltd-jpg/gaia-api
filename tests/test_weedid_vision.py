from app.services.weedid_vision import (
    _extract_json,
    _product_scope_matches,
    _registered_products,
)


def test_registered_products_requires_jurisdiction_and_registration_number():
    bundle = [
        {"product_name": "Example Herbicide", "registration_number": "REG-001",
         "country_code": "NG", "registration_status": "registered",
         "label_crops": ["maize"], "target_weeds": ["Imperata cylindrica"],
         "verified_at": "2026-11-01"},
        {"product_name": "Unregistered Product", "country_code": "NG"},
        {"product_name": "Foreign Product", "registration_number": "REG-002",
         "country_code": "GH"},
    ]
    records = _registered_products(bundle, "NG")
    assert len(records) == 1
    assert records[0]["product_name"] == "Example Herbicide"


def test_product_scope_requires_crop_and_weed_label_match():
    product = {
        "label_crops": ["maize"],
        "target_weeds": ["Imperata cylindrica"],
        "verified_at": "2026-11-01",
    }
    crop = {"scientific_name": "Zea mays", "common_names": ["maize"], "crop_key": "maize"}
    assert _product_scope_matches(product, crop, "Imperata cylindrica")
    assert not _product_scope_matches(product, crop, "Striga hermonthica")
    assert not _product_scope_matches({**product, "label_crops": []}, crop, "Imperata cylindrica")


def test_expired_or_unverified_product_scope_is_rejected():
    crop = {"scientific_name": "Zea mays", "common_names": ["maize"]}
    product = {
        "label_crops": ["maize"],
        "target_weeds": ["Imperata cylindrica"],
        "verified_at": "not-a-date",
    }
    assert not _product_scope_matches(product, crop, "Imperata cylindrica")


def test_extract_json_accepts_json_object_and_rejects_other_content():
    assert _extract_json('{"identification_status":"uncertain"}') == {
        "identification_status": "uncertain"
    }
    assert _extract_json("not json") is None
