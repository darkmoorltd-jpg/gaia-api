import numpy as np
import pytest
from app.workers.soilid_raster_worker import validate_quantile_order, validate_texture, DEPTHS, UNITS

def test_depth_and_unit_catalogue():
    assert DEPTHS["100-200cm"] == (100, 200)
    assert UNITS["phh2o"] == ("pH", 10)

def test_quantile_order_passes():
    arrays={"Q05":np.array([1,2]),"Q50":np.array([2,3]),"Q95":np.array([3,4])}
    assert validate_quantile_order(arrays)["status"] == "passed"

def test_quantile_order_rejects_inversion():
    arrays={"Q05":np.array([1]),"Q50":np.array([3]),"Q95":np.array([2])}
    with pytest.raises(ValueError,match="quantile ordering"):
        validate_quantile_order(arrays)

def test_texture_closure():
    arrays={"sand":np.array([40.]),"silt":np.array([35.]),"clay":np.array([25.])}
    assert validate_texture(arrays)["status"] == "passed"

def test_texture_flags_bad_composition():
    arrays={"sand":np.array([70.,70.]),"silt":np.array([20.,20.]),"clay":np.array([10.,5.])}
    with pytest.raises(ValueError,match="texture closure"):
        validate_texture(arrays)

def test_grouped_quantile_and_texture_qa():
    from app.workers.soilid_raster_worker import validate_grouped_qa
    layers = {
        ("phh2o","0-5cm","Q05"): np.array([4.0,5.0]),
        ("phh2o","0-5cm","Q50"): np.array([5.0,6.0]),
        ("phh2o","0-5cm","Q95"): np.array([6.0,7.0]),
        ("sand","0-5cm","Q50"): np.array([40.0]),
        ("silt","0-5cm","Q50"): np.array([35.0]),
        ("clay","0-5cm","Q50"): np.array([25.0]),
    }
    report = validate_grouped_qa(layers)
    assert report["phh2o/0-5cm/quantiles"]["status"] == "passed"
    assert report["texture/0-5cm"]["status"] == "passed"

def test_grouped_qa_marks_incomplete_groups_partial():
    from app.workers.soilid_raster_worker import validate_grouped_qa
    report = validate_grouped_qa({("phh2o","0-5cm","Q50"): np.array([5.0])})
    assert report["phh2o/0-5cm/quantiles"]["status"] == "partial"
    assert report["texture/0-5cm"]["status"] == "partial"
