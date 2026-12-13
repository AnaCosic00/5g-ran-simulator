from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
import json

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as api:
        yield api


STATE = "/api/simulation/state"
STEP = "/api/simulation/step"
RESET = "/api/simulation/reset"
CONFIG = "/api/simulation/config"
HISTORY = "/api/metrics/history"


def test_health_docs_and_initial_state(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    assert len(client.get("/openapi.json").json()["paths"]) == 15
    state = client.get(STATE).json()
    assert state["tick"] == state["timestamp_s"] == 0
    assert state["config"]["time_step"] == 1
    assert state["scenario"] == "default"
    assert len(state["devices"]) == 10
    assert len(state["base_stations"]) == 3
    assert state["metrics"] == client.get("/api/metrics").json()
    assert state["metrics"]["connected_devices"] == 10
    assert len(client.get(HISTORY).json()) == 1


def test_devices_and_stations(client: TestClient) -> None:
    state = client.get(STATE).json()
    assert client.get("/api/devices").json() == state["devices"]
    assert client.get("/api/base-stations").json() == state["base_stations"]
    first = client.get("/api/devices/1").json()
    assert first == state["devices"][0]
    assert first["metrics"]["station_id"] == first["connected_base_station_id"]
    assert client.get("/api/devices/999").status_code == 404
    assert client.get("/api/devices/abc").status_code == 422


def test_step_history_and_capacity(client: TestClient) -> None:
    state = client.post(STEP, json={"steps": 100}).json()
    assert state["tick"] == 100
    history = client.get(HISTORY, params={"limit": 1000}).json()
    assert len(history) == 101
    assert client.get(HISTORY + "?limit=2").json() == history[-2:]
    assert history[-1]["network"] == state["metrics"]
    for snapshot in history:
        for cell in snapshot["cells"]:
            count = sum(d["station_id"] == cell["station_id"] for d in snapshot["devices"])
            assert count == cell["connected_devices"] <= cell["max_capacity"]
    for station in state["base_stations"]:
        assert station["connected_device_ids"] == [
            ue["id"] for ue in state["devices"] if ue["connected_base_station_id"] == station["id"]
        ]


def test_demo_and_reset(client: TestClient) -> None:
    initial = client.get(STATE).json()
    demo = client.post(RESET, json={"scenario": "demo"}).json()
    assert demo["base_stations"][1]["metrics"]["average_sinr_db"] is None
    state = client.post(STEP, json={"steps": 8}).json()
    assert state["metrics"]["total_handovers"] == 1
    assert state["devices"][0]["connected_base_station_id"] == 2
    event, = client.get("/api/handovers?limit=1").json()
    assert (event["source_id"], event["target_id"], event["tick"]) == (1, 2, 8)
    assert client.post(RESET).json() == initial
    assert client.get("/api/handovers").json() == []
    assert len(client.get(HISTORY).json()) == 1


def test_config_restarts_current_scenario(client: TestClient) -> None:
    client.post(RESET, json={"scenario": "demo"})
    client.post(STEP, json={"steps": 8})
    changes = {
        "time_step": 0.5, "hysteresis_db": 4, "time_to_trigger_s": 1,
        "minimum_target_rsrp_dbm": -95, "reference_loss_db": 45,
        "reference_signal_power_dbm": 10, "bandwidth_mhz": 40, "efficiency": 0,
    }
    state = client.post(CONFIG, json=changes).json()
    assert state["scenario"] == "demo"
    assert state["tick"] == state["metrics"]["total_handovers"] == 0
    assert state["devices"][0]["serving_rsrp_dbm"] == -35
    assert state["metrics"]["total_throughput_mbps"] == 0
    assert len(client.get(HISTORY).json()) == 1
    assert client.get("/api/handovers").json() == []
    updated = client.post(CONFIG, json={"noise_dbm": -90}).json()
    assert changes.items() <= updated["config"].items()
    assert client.post(STEP, json={"steps": 1}).json()["timestamp_s"] == 0.5


@pytest.mark.parametrize("path,body", [
    (STEP, {}), (STEP, {"steps": 0}), (STEP, {"steps": 101}),
    (STEP, {"steps": True}), (STEP, {"steps": 1.5}), (STEP, ["invalid"]),
    (RESET, {"scenario": "unknown"}), (CONFIG, {"time_step": 0}),
    (CONFIG, {"time_to_trigger_s": -1}), (CONFIG, {"hysteresis_db": -1}),
    (CONFIG, {"efficiency": 2}), (CONFIG, {"reference_distance_m": 0}),
    (CONFIG, {"bandwidth_mhz": -1}), (CONFIG, {"unknown": 1}),
])
def test_bad_input_preserves_state(client: TestClient, path: str, body: object) -> None:
    before = client.post(STEP, json={"steps": 1}).json()
    response = client.post(path, json=body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"]
    assert client.get(STATE).json() == before


def test_strict_json(client: TestClient) -> None:
    for raw in ('{"noise_dbm":NaN}', '{"noise_dbm":1e999}', '{'):
        response = client.post(CONFIG, content=raw, headers={"Content-Type": "application/json"})
        assert response.status_code == 422
        json.dumps(response.json(), allow_nan=False)
    json.dumps(client.get(HISTORY).json(), allow_nan=False)


def test_history_limits(client: TestClient) -> None:
    for path in (HISTORY, "/api/handovers"):
        for limit in ("0", "1001", "abc"):
            assert client.get(path, params={"limit": limit}).status_code == 422


def test_concurrent_steps(client: TestClient) -> None:
    def advance(_: int) -> int:
        return client.post(STEP, json={"steps": 2}).json()["tick"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(pool.map(advance, range(6))) == list(range(2, 13, 2))
    assert len(client.get(HISTORY).json()) == 13


def test_local_cors(client: TestClient) -> None:
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.options(STEP, headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
        })
        assert response.headers["access-control-allow-origin"] == origin


def test_history_eviction_preserves_cumulative_counts(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("backend.service.HISTORY_LIMIT", 2)
    client.post(RESET, json={"scenario": "demo"})
    state = client.post(STEP, json={"steps": 50}).json()
    assert state["metrics"]["total_handovers"] == 5
    assert len(client.get("/api/handovers").json()) == 2
    assert [s["tick"] for s in client.get(HISTORY).json()] == [49, 50]
    assert client.post(STEP, json={"steps": 1}).json()["metrics"]["total_handovers"] == 5
    assert client.post(RESET).json()["metrics"]["total_handovers"] == 0
