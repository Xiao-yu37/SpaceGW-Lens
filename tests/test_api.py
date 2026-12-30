"""Real API regression for the WeChat Mini Program backend."""
from __future__ import annotations

from starlette.testclient import TestClient

from server.app import app


def test_health_and_overview_are_real_service_metadata():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["ok"] is True
        overview = client.get("/api/overview")
        assert overview.status_code == 200
        payload = overview.json()
        assert payload["templates"] == 8
        assert len(payload["detectors"]) >= 3


def test_waveform_api_generates_complete_default_band():
    with TestClient(app) as client:
        response = client.post("/api/waveform", json={})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["ok"] is True
    summary = payload["summary"]
    assert summary["template"] == "IMRPhenomD"
    assert summary["f_active_max_hz"] > 0.008
    assert summary["n_freq_band"] > 2000
    assert "跨越 f_ISCO" in summary["stage_hint"]
    assert payload["image"].startswith("data:image/png;base64,")


def test_lens_and_snr_endpoints_return_real_point_mass_values():
    body = {
        "lens": {
            "kind": "point_mass",
            "mass_lens_msun": 1.0e8,
            "source_position_y": 1.0,
        },
        "detector": "lisa",
        "mode": "plus",
    }
    with TestClient(app) as client:
        lens = client.post("/api/lens", json=body)
        snr = client.post("/api/snr", json=body)
    assert lens.status_code == 200, lens.text
    assert snr.status_code == 200, snr.text
    lens_payload = lens.json()
    snr_payload = snr.json()
    assert lens_payload["lens"]["kind"] == "point_mass"
    assert lens_payload["snr"]["lensed"] > 0.0
    assert lens_payload["image"].startswith("data:image/png;base64,")
    assert snr_payload["lensed"] > 0.0
    assert snr_payload["unlensed"] > 0.0
    assert snr_payload["image"].startswith("data:image/png;base64,")


def test_estimate_endpoint_runs_a_real_small_pso():
    body = {
        "lens": {"kind": "point_mass"},
        "pso": {
            "particles": 2,
            "iterations": 1,
            "frequency_stride": 16,
            "noise": False,
            "seed": 7,
            "refine": False,
        },
    }
    with TestClient(app) as client:
        response = client.post("/api/estimate", json=body)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["ok"] is True
    assert payload["pso"]["evaluations"] >= 2
    assert len(payload["pso"]["best_vector"]) == 2
    assert payload["image"].startswith("data:image/png;base64,")
