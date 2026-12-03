"""Integration tests for the FastAPI pricing endpoints."""
import pytest
from datetime import date

from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


SAMPLE_REQUEST = {
    "bond": {
        "isin": "IN0020251234",
        "bond_type": "fixed_rate",
        "face_value": 100.0,
        "coupon_rate": 0.07,
        "issue_date": "2020-01-01",
        "maturity_date": "2030-01-01",
        "coupon_frequency": 2,
        "day_count": "ACT/ACT ICMA",
        "settlement_days": 2,
    },
    "market_data": {
        "valuation_date": "2025-01-01",
        "yield_curve": [
            {"tenor_years": 1.0, "yield_rate": 0.065},
            {"tenor_years": 5.0, "yield_rate": 0.070},
            {"tenor_years": 10.0, "yield_rate": 0.075},
        ],
    },
}


class TestHealthEndpoints:
    def test_health_ok(self):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "alive"

    def test_ready_ok(self):
        resp = client.get("/ready")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestPricingEndpoint:
    def test_price_bond(self):
        resp = client.post("/pricing/price", json=SAMPLE_REQUEST)
        assert resp.status_code == 200
        data = resp.json()
        assert data["isin"] == "IN0020251234"
        assert data["clean_price"] > 0
        assert data["dirty_price"] > 0
        assert data["accrued_interest"] >= 0
        assert data["yield_to_maturity"] > 0
        assert data["macaulay_duration"] > 0
        assert data["modified_duration"] > 0
        assert data["dv01"] > 0
        assert data["convexity"] > 0
        assert len(data["cash_flows"]) > 0

    def test_price_bond_with_yield_override(self):
        req = {**SAMPLE_REQUEST, "yield_override": 0.08}
        resp = client.post("/pricing/price", json=req)
        assert resp.status_code == 200
        data = resp.json()
        assert abs(data["yield_to_maturity"] - 0.08) < 1e-6

    def test_price_bond_with_target_price(self):
        req = {**SAMPLE_REQUEST, "target_price": 98.5}
        resp = client.post("/pricing/price", json=req)
        assert resp.status_code == 200
        data = resp.json()
        # Verify round-trip: reprice at solved YTM should give ~98.5
        verify_req = {**SAMPLE_REQUEST, "yield_override": data["yield_to_maturity"]}
        verify = client.post("/pricing/price", json=verify_req)
        assert abs(verify.json()["clean_price"] - 98.5) < 1e-4

    def test_dirty_equals_clean_plus_ai(self):
        resp = client.post("/pricing/price", json=SAMPLE_REQUEST)
        d = resp.json()
        assert abs(d["dirty_price"] - d["clean_price"] - d["accrued_interest"]) < 1e-6

    def test_invalid_bond_returns_422(self):
        bad_req = {**SAMPLE_REQUEST}
        bad_req = dict(SAMPLE_REQUEST)
        bad_req["bond"] = dict(bad_req["bond"])
        bad_req["bond"]["maturity_date"] = "2015-01-01"  # before issue
        resp = client.post("/pricing/price", json=bad_req)
        assert resp.status_code == 422

    def test_matured_bond_returns_422(self):
        req = dict(SAMPLE_REQUEST)
        req["bond"] = dict(req["bond"])
        req["bond"]["maturity_date"] = "2020-06-01"  # already matured
        resp = client.post("/pricing/price", json=req)
        # 422 because no future cash flows
        assert resp.status_code == 422


class TestBatchEndpoint:
    def test_batch_price_multiple(self):
        isins = [f"IN{str(i).zfill(10)}" for i in range(1, 6)]
        requests = []
        for isin in isins:
            r = dict(SAMPLE_REQUEST)
            r["bond"] = dict(r["bond"])
            r["bond"]["isin"] = isin
            requests.append(r)

        resp = client.post("/pricing/batch", json={"requests": requests})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_priced"] == 5
        assert data["total_errors"] == 0
        assert len(data["results"]) == 5

    def test_batch_error_isolation(self):
        """One bad bond should not break the rest."""
        good_req = dict(SAMPLE_REQUEST)
        # Passes Pydantic validation (maturity > issue) but fails at pricing (matured before settlement)
        bad_req = dict(SAMPLE_REQUEST)
        bad_req["bond"] = dict(bad_req["bond"])
        bad_req["bond"]["isin"] = "IN0000000002"
        bad_req["bond"]["maturity_date"] = "2020-06-01"  # after issue, before settlement → pricing error

        resp = client.post(
            "/pricing/batch",
            json={"requests": [good_req, bad_req]},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_priced"] == 1
        assert data["total_errors"] == 1
