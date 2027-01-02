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
