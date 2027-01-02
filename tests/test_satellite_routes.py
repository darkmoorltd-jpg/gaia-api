import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers import satellite


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.text = ""

    def json(self):
        return self._payload


class FakeCatalogClient:
    pages = []
    calls = []

    def __init__(self, *args, **kwargs):
        self.position = 0
        type(self).calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, *, headers, json):
        type(self).calls.append({"url": url, "headers": headers, "json": json})
        page = type(self).pages[self.position]
        self.position += 1
        return FakeResponse(page)


class NdviPixelQualityTests(unittest.TestCase):
    def test_unclassified_pixels_do_not_reduce_the_ndvi_mean(self):
        result = satellite._summarize_ndvi_pixels([
            (200, 20, 20),  # known low-NDVI legend class
            (0, 0, 0),      # no-data / unclassified
        ])
        self.assertAlmostEqual(result["ndvi"], 0.1)
        self.assertEqual(result["valid_pixel_percentage"], 50.0)
        self.assertEqual(result["unclassified_pixels"], 1)

    def test_all_no_data_pixels_do_not_produce_a_bare_soil_score(self):
        with self.assertRaisesRegex(ValueError, "No classifiable NDVI pixels"):
            satellite._summarize_ndvi_pixels([(0, 0, 0), (0, 0, 0)])


class SatelliteRouteValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = FastAPI()
        app.include_router(satellite.router)
        cls.client = TestClient(app)

    def test_ndvi_rejects_out_of_range_coordinates_and_windows(self):
        self.assertEqual(self.client.get("/satellite/ndvi", params={"lat": 86, "lon": 7}).status_code, 422)
        self.assertEqual(self.client.get("/satellite/ndvi", params={"lat": 8, "lon": 7, "days": 0}).status_code, 422)
        self.assertEqual(self.client.get("/satellite/ndvi", params={"lat": 8, "lon": 7, "time_mode": "arbitrary"}).status_code, 422)

    def test_wmts_rejects_invalid_zoom_and_time_mode(self):
        self.assertEqual(self.client.get("/satellite/wmts", params={"lat": 8, "lon": 7, "z": 99}).status_code, 422)
        self.assertEqual(self.client.get("/satellite/wmts", params={"lat": 8, "lon": 7, "time_mode": "arbitrary"}).status_code, 422)

    def test_process_tile_rejects_unbounded_resource_parameters(self):
        self.assertEqual(self.client.get("/satellite/tile", params={"lat": 8, "lon": 7, "days": 0}).status_code, 422)
        self.assertEqual(self.client.get("/satellite/tile", params={"lat": 8, "lon": 7, "size": 8192}).status_code, 422)



class FakeWmtsResponse:
    status_code = 200
    text = ""
    content = bytes([137, 80, 78, 71])


class FakeWmtsClient:
    calls = []

    def __init__(self, *args, **kwargs):
        type(self).calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get(self, url, *, headers):
        type(self).calls.append({"url": url, "headers": headers})
        return FakeWmtsResponse()


class WmtsProxyTests(unittest.IsolatedAsyncioTestCase):
    async def test_latest_window_rolls_forward_and_token_is_not_in_url(self):
        with patch.object(satellite, "INSTANCE_ID", "test-instance"), patch.object(
            satellite, "_get_token", new=AsyncMock(return_value="secret-test-token")
        ), patch("app.routers.satellite.httpx.AsyncClient", FakeWmtsClient):
            await satellite.satellite_wmts(
                lat=8.9, lon=7.1, layer="NDVI", z=14, time_mode="latest"
            )

        request = FakeWmtsClient.calls[0]
        today = satellite.time.strftime("%Y-%m-%d", satellite.time.gmtime())
        self.assertIn("TIME=", request["url"])
        self.assertTrue(request["url"].endswith(today))
        self.assertNotIn("access_token=", request["url"])
        self.assertEqual(request["headers"]["Authorization"], "Bearer secret-test-token")

    async def test_unsupported_layer_is_rejected_before_upstream_call(self):
        with patch.object(satellite, "INSTANCE_ID", "test-instance"):
            with self.assertRaises(Exception) as raised:
                await satellite.satellite_wmts(
                    lat=8.9, lon=7.1, layer="UNTRUSTED", z=14, time_mode="latest"
                )
        self.assertEqual(getattr(raised.exception, "status_code", None), 400)


class CatalogPaginationTests(unittest.IsolatedAsyncioTestCase):
    async def test_catalog_uses_cql2_text_and_fetches_bounded_pages(self):
        FakeCatalogClient.pages = [
            {"features": [{"id": "scene-a", "properties": {"datetime": "2026-02-01T00:00:00Z", "eo:cloud_cover": 12}}], "context": {"next": 100}},
            {"features": [{"id": "scene-b", "properties": {"datetime": "2026-01-01T00:00:00Z", "eo:cloud_cover": 18}}], "context": {}},
        ]
        with patch.object(satellite, "_get_token", new=AsyncMock(return_value="test-token")), patch(
            "app.routers.satellite.httpx.AsyncClient", FakeCatalogClient
        ):
            result = await satellite.satellite_imagery_metadata(
                lat=8.9, lon=7.1, year=2026, date_from=None, date_to=None, max_cloud=80
            )

        self.assertTrue(result["ok"])
        self.assertEqual(result["scene_count"], 2)
        self.assertEqual(result["pages_fetched"], 2)
        self.assertFalse(result["results_truncated"])
        self.assertEqual(result["latest_scene"]["scene_id"], "scene-a")
        self.assertEqual(len(FakeCatalogClient.calls), 2)
        first_request = FakeCatalogClient.calls[0]["json"]
        self.assertEqual(first_request["filter-lang"], "cql2-text")
        self.assertEqual(first_request["filter"], "eo:cloud_cover <= 80")
        self.assertEqual(FakeCatalogClient.calls[1]["json"]["next"], 100)

    async def test_catalog_marks_results_truncated_after_page_cap(self):
        FakeCatalogClient.pages = [
            {"features": [], "context": {"next": 100}},
            {"features": [], "context": {"next": 200}},
            {"features": [], "context": {"next": 300}},
        ]
        with patch.object(satellite, "_get_token", new=AsyncMock(return_value="test-token")), patch(
            "app.routers.satellite.httpx.AsyncClient", FakeCatalogClient
        ):
            result = await satellite.satellite_imagery_metadata(
                lat=8.9, lon=7.1, year=2026, date_from=None, date_to=None, max_cloud=80
            )

        self.assertEqual(result["pages_fetched"], 3)
        self.assertTrue(result["results_truncated"])
        self.assertEqual(len(FakeCatalogClient.calls), 3)


if __name__ == "__main__":
    unittest.main()
