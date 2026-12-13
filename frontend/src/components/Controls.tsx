import { useRef, useState } from "react";
import {
  Play,
  Pause,
  RotateCcw,
  StepForward,
  SlidersHorizontal,
  X,
} from "lucide-react";
import type { Command, Config, Message, Scenario } from "../types";
const fields: Record<keyof Config, [string, number, number, boolean?]> = {
  time_step: ["Time step (s)", 0, 3600, true],
  hysteresis_db: ["Hysteresis (dB)", 0, 400],
  time_to_trigger_s: ["Time-to-trigger (s)", 0, 86400],
  minimum_target_rsrp_dbm: ["Minimum target RSRP (dBm)", -300, 100],
  minimum_rsrp_dbm: ["Coverage threshold (dBm)", -300, 100],
  reference_distance_m: ["Reference distance (m)", 0.001, 10000],
  reference_loss_db: ["Reference loss (dB)", 0, 300],
  path_loss_exponent: ["Path loss exponent", 0, 10, true],
  reference_signal_power_dbm: ["Reference power (dBm)", -300, 100],
  bandwidth_mhz: ["Bandwidth (MHz)", 0, 10000, true],
  noise_dbm: ["Noise (dBm)", -300, 100],
  efficiency: ["Throughput efficiency", 0, 1],
  base_latency_ms: ["Base latency (ms)", 0, 60000, true],
};
interface Props {
  state: Message;
  disabled: boolean;
  control: (command: Command) => Promise<boolean>;
  error: string;
}
export function Controls({ state, disabled, control, error }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [interval, setIntervalValue] = useState(1);
  const { status, scenario } = state;
  const running = status === "running";
  return (
    <>
      <fieldset
        disabled={disabled}
        className="controls flex flex-wrap items-center gap-2"
      >
        <label>
          Scenario
          <select
            value={scenario}
            title="Changing scenario resets the simulation"
            onChange={(e) =>
              control({
                action: "reset",
                body: { scenario: e.target.value as Scenario },
              })
            }
          >
            <option value="default">Default network</option>
            <option value="demo">Handover demo</option>
          </select>
        </label>
        <label>
          Interval
          <select
            disabled={status !== "stopped"}
            value={status === "stopped" ? interval : state.update_interval_s}
            onChange={(e) => setIntervalValue(+e.target.value)}
          >
            {Array.from(
              new Set([0.1, 0.25, 0.5, 1, 2, 5, state.update_interval_s]),
            ).map((s) => (
              <option key={s} value={s}>
                {s} s
              </option>
            ))}
          </select>
        </label>
        <button
          className="primary"
          onClick={() =>
            control(
              running
                ? { action: "pause" }
                : status === "paused"
                  ? { action: "resume" }
                  : { action: "start", body: { update_interval_s: interval } },
            )
          }
        >
          {running ? <Pause /> : <Play />}
          {running ? "Pause" : status === "paused" ? "Resume" : "Start"}
        </button>
        <button
          disabled={running}
          onClick={() => control({ action: "step", body: { steps: 1 } })}
        >
          <StepForward />
          Step
        </button>
        <button
          onClick={() => control({ action: "reset", body: { scenario } })}
        >
          <RotateCcw />
          Reset
        </button>
        <button
          className="md:ml-auto"
          onClick={() => {
            dialog.current?.querySelector("form")?.reset();
            dialog.current?.showModal();
          }}
        >
          <SlidersHorizontal />
          Configure
        </button>
      </fieldset>
      <dialog ref={dialog} aria-labelledby="config">
        <form
          key={JSON.stringify(state.config)}
          onSubmit={async (e) => {
            e.preventDefault();
            const config = { ...state.config };
            const data = new FormData(e.currentTarget);
            for (const k of Object.keys(config) as (keyof Config)[])
              config[k] = Number(data.get(k));
            if (await control({ action: "config", body: config }))
              dialog.current?.close();
          }}
        >
          <div className="flex items-center justify-between">
            <h2 id="config">Simulation configuration</h2>
            <button
              type="button"
              aria-label="Close"
              onClick={() => dialog.current?.close()}
            >
              <X />
            </button>
          </div>
          <p className="my-4 text-amber-300">
            Applying changes stops the simulation, resets the clock and clears
            both histories.
          </p>
          <div className="grid gap-3 sm:grid-cols-2">
            {(Object.keys(fields) as (keyof Config)[]).map((k) => {
              const [name, min, max, positive] = fields[k];
              return (
                <label key={k}>
                  {name}
                  <input
                    required
                    type="number"
                    step="any"
                    min={positive ? Number.MIN_VALUE : min}
                    max={max}
                    name={k}
                    defaultValue={state.config[k]}
                  />
                </label>
              );
            })}
          </div>
          {error && <p role="alert">{error}</p>}
          <button disabled={disabled} className="primary mt-5">
            Apply & reset
          </button>
        </form>
      </dialog>
    </>
  );
}
