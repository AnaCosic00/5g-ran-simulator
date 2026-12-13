# 5G RAN Monitor

A local simulator for exploring how device motion, neighboring signals and finite cell capacity affect mobility decisions. Follow a user equipment (UE) device across a 100 × 100 m map, change a handover parameter and compare the resulting event and KPI traces.

This educational approximation covers selected 5G Radio Access Network concepts. It does not implement the full 3GPP procedures, connect to telecom infrastructure or measure a live network.

![Edge capture of the paused default network with live KPI traces and the UE inspector](docs/network.png)

## What to explore

- A reproducible ten-device, three-cell scenario with reflective boundaries and initial capacity-aware association.
- An A3-inspired handover decision with per-device timers, target admission checks and an event log.
- Estimated RSRP, SINR, throughput, latency, coverage and cell occupancy. Select a UE on the SVG map or in the table to inspect its signals.
- Manual stepping and automatic playback with independent simulated and wall-clock intervals.

## Architecture

```mermaid
flowchart LR
  UI[React dashboard] -->|REST commands| API[FastAPI]
  API --> Runner[asyncio runner]
  Runner --> Service[SimulationService]
  Service --> Engine[Simulation]
  Engine --> Radio[Radio estimates]
  Radio --> HO[Handover decisions]
  HO --> KPI[Metric snapshots]
  KPI --> Service
  Service -->|REST history| UI
  Runner -->|State and event deltas| WS[WebSocket manager]
  WS --> UI
```

| Directory | Contents |
| --- | --- |
| `backend/` | Python simulation, FastAPI, Pydantic contracts, asyncio, Uvicorn |
| `tests/` | pytest unit, REST, concurrency and WebSocket tests |
| `frontend/src/` | React 19, TypeScript, Tailwind CSS 4, Recharts, Lucide, Fetch and native WebSocket |
| `frontend/tests/` | Node data tests and Playwright Core smoke test using Edge |
| `docs/` | [Architecture](docs/ARCHITECTURE.md), [models](docs/RADIO_MODEL.md), [five-minute demo](docs/DEMO.md), [interview notes in Croatian](docs/INTERVIEW_PREPARATION.md) |

## Windows setup

Start in the cloned repository root. The reference environment is Windows 11, Python 3.15, Node.js 26 and npm 11. Use a recent Node version with native TypeScript stripping for the data tests. The browser test requires installed Microsoft Edge.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm.cmd ci
cd ..
```

In terminal 1, start one backend worker from the root.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In terminal 2, also starting from the root, run Vite.

```powershell
cd frontend
npm.cmd run dev
```

Open [the dashboard](http://localhost:5173) and [Swagger UI](http://127.0.0.1:8000/docs). The initial state is stopped at tick 0. Stop each process with Ctrl+C. A server restart clears the in-memory simulation.

Defaults work without an environment file. To override them, copy `frontend/.env.example` to `frontend/.env.local` and restart Vite. `VITE_API_URL` defaults to `http://127.0.0.1:8000/api` including the API prefix. `VITE_WS_URL` defaults to `ws://127.0.0.1:8000/ws/simulation`. Vite variables are visible in the browser. Keep secrets out of them. Use localhost or 127.0.0.1 on port 5173 for the frontend.

## Reproduce a handover

Choose **Handover demo**, leave the default parameters and press **Step** eight times. The UE starts at (10, 50) and moves 10 m east each second. Cell 2 first qualifies at t = 5 s. At t = 8 s the log shows UE 1 moving from cell 1 to 2. Compare with the standalone command below.

```powershell
.\.venv\Scripts\python.exe -m backend.simulation --demo
```

## REST and live updates

All paths below start with `/api`. See [OpenAPI](http://127.0.0.1:8000/openapi.json) for exact types and parameter bounds.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Process health |
| GET | `/simulation/state`, `/simulation/status` | Full network or lifecycle and client count |
| GET | `/devices`, `/devices/{device_id}`, `/base-stations` | Inventory and measurements |
| GET | `/metrics` | Latest network KPIs |
| GET | `/metrics/history`, `/handovers` | Latest entries in chronological order, `limit` 1–1000, default 100 |
| POST | `/simulation/start` | `{"update_interval_s":1}`, range 0.1–5 real seconds |
| POST | `/simulation/pause`, `/simulation/resume` | Preserve state, resume at prior cadence |
| POST | `/simulation/step` | `{"steps":1}`, 1–100 when stopped or paused |
| POST | `/simulation/reset` | `{"scenario":"demo"}` or `{"scenario":"default"}`, restore defaults |
| POST | `/simulation/config` | Partial update such as `{"time_to_trigger_s":1}`, keep other simulation parameters |

Reset and configuration both stop playback, clear both histories and produce a fresh tick-zero snapshot. Invalid requests return 422, unknown UE IDs 404 and conflicting transitions 409.

Subscribe to `/ws/simulation` for an initial `state` message and subsequent full states with lifecycle, timing, cells, UEs, metrics and `new_handovers`. A manual batch sends its final state with all events from the batch. After a reconnect the dashboard recovers history over REST. The server retains the latest 1,000 snapshots and 1,000 events independently, preserving the cumulative handover count. Charts display up to 100 samples.

## Verification

Run from the root with ports 5173 and 18008 free for the browser test. Stop Vite first.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
cd frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
node tests/browser.mjs
```

## Assumptions and next steps

The model uses log-distance loss, RSRP proxies for co-channel interference, equal bandwidth sharing and an efficiency-scaled Shannon estimate. Latency is a bounded heuristic. See [worked examples](docs/RADIO_MODEL.md). There is no scheduling, fading, RRC signaling or traffic model. One unauthenticated process shares state across local clients. Sampling can miss short changes and wall-clock playback can drift.

Useful next experiments would compare alternative mobility traces, model traffic-dependent interference and quantify how often short trigger times produce rapid return transfers.
