import asyncio
from collections.abc import Iterator

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.websocket_manager import WebSocketManager

API = "/api/simulation/"
WS = "/ws/simulation"


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as api:
        yield api


def test_connections_and_origins(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(WS, headers={"origin": "https://example.org"}):
            pass
    with client.websocket_connect(WS, headers={"origin": "http://localhost:5173"}) as first:
        initial = first.receive_json()
        assert initial["type"] == "state" and initial["status"] == "stopped"
        assert initial["tick"] == 0 and initial["new_handovers"] == []
        assert initial["devices"] == client.get("/api/devices").json()
        with client.websocket_connect(WS, headers={"origin": "http://127.0.0.1:5173"}) as second:
            assert second.receive_json() == initial
            assert client.get(API + "status").json()["connected_clients"] == 2
            client.post(API + "step", json={"steps": 2})
            update = first.receive_json()
            assert update == second.receive_json()
            assert update["tick"] == 2
        assert client.get(API + "status").json()["connected_clients"] == 1
    assert client.get(API + "status").json()["connected_clients"] == 0


def test_automatic_clock_and_pause(client: TestClient) -> None:
    client.post(API + "config", json={"time_step": 0.25})
    with client.websocket_connect(WS) as ws:
        ws.receive_json()
        client.post(API + "start", json={"update_interval_s": 0.1})
        assert ws.receive_json()["status"] == "running"
        tick = ws.receive_json()
        assert (tick["tick"], tick["timestamp_s"]) == (1, 0.25)
        paused = client.post(API + "pause").json()
        # Drain any ticks already queued before pause on a busy test machine.
        while (message := ws.receive_json())["status"] == "running":
            assert message["tick"] <= paused["tick"]
        assert message["status"] == "paused"
        assert message["tick"] == paused["tick"]
        client.post(API + "step", json={"steps": 1})
        assert ws.receive_json()["tick"] == paused["tick"] + 1
        resumed = client.post(API + "resume").json()
        assert resumed["update_interval_s"] == 0.1
        assert ws.receive_json()["status"] == "running"
        assert ws.receive_json()["tick"] == paused["tick"] + 2


def test_conflicts_and_default_interval(client: TestClient) -> None:
    for action in ("pause", "resume"):
        assert client.post(API + action).status_code == 409
    assert client.post(API + "start").json()["update_interval_s"] == 1
    task = client.app.state.runner._task
    assert client.post(API + "start").status_code == 409
    assert client.app.state.runner._task is task
    response = client.post(API + "step", json={"steps": 1})
    assert response.status_code == 409 and "Pause" in response.json()["detail"]


@pytest.mark.parametrize("value", [0.09, 5.01, True, "1", None])
def test_bad_intervals(client: TestClient, value: object) -> None:
    assert client.post(API + "start", json={"update_interval_s": value}).status_code == 422
    assert client.get(API + "status").json()["status"] == "stopped"


@pytest.mark.parametrize("action,body", [("reset", {"scenario": "demo"}), ("config", {"time_step": 2})])
def test_restart_stops_loop(client: TestClient, action: str, body: dict) -> None:
    client.post(API + "step", json={"steps": 2})
    with client.websocket_connect(WS) as ws:
        assert ws.receive_json()["tick"] == 2
        client.post(API + "start", json={"update_interval_s": 5})
        assert ws.receive_json()["status"] == "running"
        task = client.app.state.runner._task
        state = client.post(API + action, json=body).json()
        message = ws.receive_json()
        assert task.cancelled()
        assert message["status"] == "stopped"
        assert message["tick"] == state["tick"] == 0
        assert message["config"] == state["config"]
        assert message["devices"] == state["devices"]


def test_handover_delta(client: TestClient) -> None:
    client.post(API + "reset", json={"scenario": "demo"})
    with client.websocket_connect(WS) as ws:
        ws.receive_json()
        client.post(API + "step", json={"steps": 9})
        message = ws.receive_json()
        assert message["new_handovers"] == client.get("/api/handovers").json()
        assert message["new_handovers"][0]["tick"] == 8
        client.post(API + "start", json={"update_interval_s": 5})
        assert ws.receive_json()["new_handovers"] == []
        with client.websocket_connect(WS) as other:
            assert other.receive_json()["new_handovers"] == []


class FakeSocket:
    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.closed = asyncio.Event()
        self.sent = asyncio.Queue()

    async def accept(self) -> None:
        pass

    async def send_text(self, text: str) -> None:
        if self.mode == "broken":
            raise OSError("disconnected")
        if self.mode == "slow":
            await asyncio.Event().wait()
        await self.sent.put(text)

    async def close(self, code: int) -> None:
        self.closed.set()


def test_writer_isolation_and_shutdown() -> None:
    async def exercise() -> None:
        manager = WebSocketManager()
        good, bad, slow = [FakeSocket(mode) for mode in ("good", "broken", "slow")]
        for socket in (good, bad, slow):
            await manager.connect(socket, lambda: "hello")
        assert await good.sent.get() == "hello"
        await bad.closed.wait()
        for i in range(20):
            manager.broadcast(str(i))
            assert await good.sent.get() == str(i)
        await slow.closed.wait()
        assert manager.count == 1
        await manager.shutdown()
        assert good.closed.is_set() and manager.count == 0

    asyncio.run(asyncio.wait_for(exercise(), timeout=2))


def test_lifespan_cancels_running_task() -> None:
    app = create_app()
    with TestClient(app) as client:
        client.post(API + "start")
        task = app.state.runner._task
    assert task.cancelled()
    assert app.state.runner.lifecycle == "stopped"
