# Five-minute interview demo

Install dependencies once using the [README](../README.md). Before the interview, check that ports 8000 and 5173 are free. Use a single dashboard tab. Both terminals start in the project root.

## 0:00–0:40 | Start locally

Terminal A

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Terminal B

```powershell
cd frontend
npm.cmd run dev
```

Open [5G RAN Monitor](http://localhost:5173). Explain that this is a synthetic educational network. Expect WebSocket connected, Stopped, tick 0 and ten connected UEs. The three loads are 4/4, 4/4 and 2/4.

## 0:40–1:35 | Read a live network

Select UE 3 on the grid. Set Interval to 0.5 s, click Start and point to serving power, candidate powers and throughput. A wall half-second advances one simulated second. Scroll to the four charts, then Pause, Step once and Resume. Show that each cell stays within capacity. Select a UE from the table to reopen its inspector. Pause again.

## 1:35–2:40 | Predict the handover

Choose Handover demo. This resets the network. Press Step five times. At x = 60 m the new cell is stronger by 6.66 dB. The timer has just started. Step twice more and check that UE 1 still belongs to gNB 1. Step once to tick 8. The log shows 1 → 2 at 8 s and the occupied slot moves to cell 2. Explain why this model has no signaling delay.

## 2:40–3:25 | Change one variable

Open Configure. Set Time-to-trigger to 1 s, leave hysteresis at 3 dB and apply. Show that time and histories restart. Step six times. The condition still starts at tick 5 but the handover now occurs at tick 6. Compare faster reaction with the risk of switching on brief improvements. Reset restores defaults.

## 3:25–4:05 | Inspect the API

Open [Swagger](http://127.0.0.1:8000/docs). Execute GET `/api/simulation/status`, then POST `/api/simulation/step` with `{"steps":8}`. GET `/api/handovers?limit=1` returns the original tick-8 transfer. The browser receives a single batch update. Explain the difference between HTTP commands and the persistent WebSocket.

## 4:05–5:00 | Show evidence and limits

In a third PowerShell terminal at the root run

```powershell
.\.venv\Scripts\python.exe -m pytest -q
cd frontend
npm.cmd test
```

Show the capacity contention test in `tests/test_handover.py` and the reset test in `frontend/tests/data.test.mjs`. Mention the equal-share throughput model, one in-memory process and lack of real radio measurements. Stop both servers with Ctrl+C.

If the dashboard is disconnected, check [health](http://127.0.0.1:8000/api/health) and the frontend origin. For a terminal-only fallback run `.\.venv\Scripts\python.exe -m backend.simulation --demo` from the root.
