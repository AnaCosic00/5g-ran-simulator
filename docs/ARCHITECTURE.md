# Architecture and execution

One FastAPI lifespan owns a SimulationService, SimulationRunner and WebSocketManager. All tabs share one run. A second worker would create another clock and history. Restarting creates an independent tick-zero network.

## Module boundaries

| Backend module | Responsibility |
| --- | --- |
| `models.py` | Mutable BaseStation and UserEquipment records, independent candidate dictionaries and pending timers |
| `simulation.py` | Seeded layout, initial association, movement, measurements, tick order, CLI and demo factory |
| `radio.py` | Frozen RadioModel, parameter checks and log-distance estimates |
| `handover.py` | HandoverConfig, ready_target, evaluate_handovers and immutable HandoverEvent records |
| `metrics.py` | Unit conversion, PerformanceConfig, SINR, bandwidth sharing, latency and frozen snapshots |
| `schemas.py` | Strict Pydantic commands, typed responses, SimulationStatus and StateMessage |
| `service.py` | Lock-protected simulation replacement, command batches, state copies and history slices |
| `runner.py` | Lifecycle transitions, wall-clock task, handover deltas and publication |
| `websocket_manager.py` | Per-client bounded queues, writers and cleanup |
| `main.py` | App factory, lifespan, REST routing, CORS, origin checks, error mapping and socket endpoint |

## One run

1. The service builds a replacement locally. Simulation creates a private Random(42), draws ten positions before velocities and places three capacity-four stations. The demo factory substitutes two capacity-one stations and one UE.
2. Apply validated parameters and process devices in list order. Pick the nearest station with room. Ties follow station order. Unassigned devices remain disconnected. Measure every link and capture tick zero before publishing the replacement.
3. For each step, reflect movement independently on each axis using a period of 200 m. Folding the second half handles multiple crossings. At an exact boundary point velocity inward.
4. Recalculate all received powers, separate serving from candidates, increment tick and evaluate transfers. Decisions share one availability snapshot. Apply in device order with a final capacity check. Newly freed slots become candidates next tick. Swap the serving and candidate readings at the same position.
5. Append successful transfers, then build device, cell and network metrics. Frozen dataclasses and tuples avoid references to changing UE dictionaries. Timestamp = tick × configured time step.
6. After each service batch retain the latest 1,000 entries per history. Expired events count toward total handovers. At most ten UEs can transfer once per tick across at most 100 ticks per API command, so the latest batch fits. Standalone Simulation callers keep their full history unless they explicitly trim it.

Time per tick scales primarily with UEs × cells. The bounded lists still move references on eviction. This keeps slicing simple at the project's scale. State reads copy each UE and assemble each station's membership.

## Requests and concurrency

An HTTP POST passes through FastAPI and strict Pydantic validation. For example, step rejects a string or 101 with 422. The runner serializes mutations with asyncio.Lock and rejects manual steps during playback with LifecycleConflict (409). SimulationService takes a threading.RLock for synchronous methods because a write can call state() recursively and synchronous GET handlers may run in worker threads. No blocking lock spans an await. A failed configuration validation leaves the active run unchanged. Unknown devices return 404. Validation errors omit raw inputs to avoid echoing non-finite numbers.

The runner waits with asyncio.sleep before each automatic step. Execution time adds drift, but simulated timestamps stay deterministic. Pause cancels and joins the loop while preserving the interval. Resume starts a fresh wait. Reset and config cancel first, restore the runner interval to one second and replace the network. The dashboard can retain its locally chosen next-start interval. Synchronous batches can briefly occupy the event loop.

## WebSocket and browser

Browser origins are checked separately from HTTP CORS. Native clients can omit Origin. Acceptance queues the greeting before another broadcast can intervene. The runner computes the increase in total handovers and publishes only that many recent events. Lifecycle messages and greetings have an empty delta. One queue per client holds 16 messages. Overflow or a two-second send timeout isolates that client. Closure has a one-second timeout. Shutdown cancels the loop, writers and sockets.

- `src/main.tsx` owns selection and layout. `styles.css` adapts the grid, focus and scrolling. `types.ts` mirrors API contracts at compile time.
- `api.ts` wraps Fetch. `hooks/useSimulation.ts` defers socket creation during the StrictMode probe, buffers messages while fetching histories and cleans up timers, requests and listeners. Reconnect waits start at 0.5 s and cap at 10 s. Stale data remains labeled and controls are disabled while disconnected.
- `data.ts` merges a tick once, clears old runs on tick zero, rollback or scenario change and keys transfers by tick, UE, source and target. State updates come from the socket. REST command responses report acceptance or failure.
- `components/Controls.tsx` maps lifecycle to valid actions and resets canceled edits before reopening. `Topology.tsx` projects the map and highlights transfers. `Monitoring.tsx` renders tables, KPIs, inspector and Recharts.
- `vite.config.ts` enables React and Tailwind and groups chart dependencies. `tests/data.test.mjs` checks transformations. `tests/browser.mjs` starts an isolated server and exercises Edge.

The two REST histories are separate reads. A connection interrupted beyond retention cannot reconstruct all events. An external multi-step request delivers one live chart point for the batch, while REST stores individual ticks. There is no durable replay or session isolation.
