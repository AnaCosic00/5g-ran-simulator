import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { Radio, Clock3 } from "lucide-react";
import { useSimulation } from "./hooks/useSimulation";
import { Controls } from "./components/Controls";
import { Topology } from "./components/Topology";
import {
  Kpis,
  Cells,
  Charts,
  Devices,
  Inspector,
  Events,
} from "./components/Monitoring";
import "./styles.css";
function App() {
  const { feed, connection, error, control, busy } = useSimulation();
  const [selected, select] = useState(1);
  const state = feed?.state;
  const ue = state?.devices.find((d) => d.id === selected) ?? state?.devices[0];
  const online = connection === "Connected";
  return (
    <>
      <header>
        <div className="wrap flex flex-wrap items-center gap-4">
          <div className="brand">
            <Radio size={27} />
          </div>
          <div>
            <h1>5G RAN Monitor</h1>Real-Time Network Simulation
          </div>
          <div className="status flex flex-wrap items-center gap-4 ml-auto">
            <span role="status" className={online ? "green" : "amber"}>
              <i />
              WebSocket {connection.toLowerCase()}
            </span>
            {state && (
              <>
                <span className={"badge " + state.status}>
                  <i />
                  {state.status}
                </span>
                <span>
                  Tick <b>{state.tick}</b>
                </span>
                <span className="flex gap-2 items-center">
                  <Clock3 size={15} />
                  <b>{+state.timestamp_s.toFixed(5)} s</b>
                </span>
              </>
            )}
          </div>
        </div>
      </header>
      <main className="wrap">
        {error && <p role="alert">{error}</p>}
        {!online && (
          <p className="amber" role="status">
            {connection === "Connecting"
              ? "Loading network state…"
              : "Connection lost. Retrying automatically… " +
                (feed
                  ? "Showing last received data."
                  : "Check that the backend is running.")}
          </p>
        )}
        {state && feed && (
          <>
            <Controls
              state={state}
              control={control}
              disabled={busy || !online}
              error={error}
            />
            <Kpis network={state.metrics} />
            <div className="overview">
              <Topology
                state={state}
                selected={ue?.id ?? selected}
                select={select}
              />
              <div className="side">
                <Cells cells={state.base_stations} />
                {ue && (
                  <div id="inspector">
                    <Inspector ue={ue} />
                  </div>
                )}
              </div>
            </div>
            <Charts points={feed.points} />
            <Devices
              devices={state.devices}
              selected={ue?.id ?? selected}
              select={(id) => {
                select(id);
                document
                  .getElementById("inspector")
                  ?.scrollIntoView({ block: "center" });
              }}
            />
            <Events events={feed.events} />
            <footer>
              Educational 5G RAN simulation · All measurements and performance
              figures are estimates.
            </footer>
          </>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
