from app.routers.satellite import _evalscript


def test_spectral_index_evalscripts_use_expected_sentinel_bands_and_formulas():
    cases = {
        "NDVI": (["B04", "B08"], "(s.B08 - s.B04) / (s.B08 + s.B04 + 0.0001)"),
        "NDMI": (["B08", "B11"], "(s.B08 - s.B11) / (s.B08 + s.B11 + 0.0001)"),
        "NDWI": (["B03", "B08"], "(s.B03 - s.B08) / (s.B03 + s.B08 + 0.0001)"),
        "SAVI": (["B04", "B08"], "1.5 * (s.B08 - s.B04) / (s.B08 + s.B04 + 0.5)"),
        "EVI": (["B02", "B04", "B08"], "2.5 * (s.B08 - s.B04) / (s.B08 + 6*s.B04 - 7.5*s.B02 + 1)"),
    }
    for layer, (bands, formula) in cases.items():
        script = _evalscript(layer)
        assert "function evaluatePixel(s)" in script
        assert formula in script
        for band in bands:
            assert band in script
        assert "output: { bands: 3" in script


def test_moisture_alias_uses_ndmi_formula():
    assert "(s.B08 - s.B11) / (s.B08 + s.B11 + 0.0001)" in _evalscript("MOISTURE")
    assert "(s.B08 - s.B11) / (s.B08 + s.B11 + 0.0001)" in _evalscript("NDMI")


def test_true_colour_layer_remains_available():
    script = _evalscript("TRUE_COLOR")
    assert '"B04","B03","B02"' in script


def test_unsupported_layer_is_rejected():
    import pytest

    with pytest.raises(ValueError, match="Unsupported satellite layer"):
        _evalscript("NDVI2")


def test_ndwi_and_ndmi_use_distinct_water_and_moisture_palettes():
    ndwi = _evalscript("NDWI")
    ndmi = _evalscript("NDMI")
    assert 'if ("NDWI" === "NDWI")' in ndwi
    assert "0.04, 0.28, 0.85" in ndwi
    assert "0.08, 0.32, 0.88" in ndmi

def test_spectral_index_evalscript_declares_input_as_object_array():
    for layer in ("NDVI", "NDMI", "NDWI", "SAVI", "EVI"):
        script = _evalscript(layer)
        setup = script.split("function setup()", 1)[1].split("function evaluatePixel", 1)[0]
        assert "input: [{ bands:" in setup
        assert "input: { bands:" not in setup
