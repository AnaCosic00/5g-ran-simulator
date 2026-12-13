import {
  Activity,
  ArrowRightLeft,
  ChartNoAxesCombined,
  Gauge,
  RadioTower,
  Signal,
  Smartphone,
  Timer,
  UsersRound,
  Waypoints,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { eventKey, fmt, type Feed } from "../data";
import type { Cell, Device, Handover, Network } from "../types";
import { color } from "./Topology";
const series = [
  ["average_rsrp_dbm", "Average RSRP", "dBm", Signal, "#62afff"],
  ["average_sinr_db", "Average SINR", "dB", Activity, "#40dcb2"],
  ["total_throughput_mbps", "Throughput", "Mbps", Gauge, "#b390ff"],
  ["average_latency_ms", "Est. latency", "ms", Timer, "#f9bb70"],
] as const;
export function Kpis({ network: n }: { network: Network }) {
  return (
    <div className="kpis">
      <article>
        <div>
          <UsersRound />
          Connected UEs
        </div>
        <b>{n.connected_devices}</b>{" "}
        <small>{n.disconnected_devices} offline</small>
      </article>
      {series.map(([key, label, unit, Icon, ink]) => (
        <article key={key}>
          <div>
            <Icon color={ink} />
            {label}
          </div>
          <b>{fmt(n[key])}</b> {unit}
        </article>
      ))}
      <article>
        <div>
          <Waypoints color="#40dcb2" />
          Coverage
        </div>
        <b>{fmt(n.coverage_percent)}</b> %
      </article>
      <article>
        <div>
          <ArrowRightLeft color="#b390ff" />
          Handovers
        </div>
        <b>{n.total_handovers}</b>
      </article>
    </div>
  );
}
export function Cells({ cells }: { cells: Cell[] }) {
  return (
    <section>
      <h2>
        <RadioTower />
        Base stations<small>{cells.length} cells</small>
      </h2>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {["Cell", "UEs", "Load", "Mbps", "RSRP · dBm", "SINR · dB"].map(
                (t) => (
                  <th key={t}>{t}</th>
                ),
              )}
            </tr>
          </thead>
          <tbody>
            {cells.map((c) => {
              const m = c.metrics;
              return (
                <tr key={c.id}>
                  <td style={{ color: color(c.id) }}>
                    <i style={{ background: color(c.id) }} />
                    gNB {c.id}
                  </td>
                  <td>
                    {m.connected_devices} / {m.max_capacity}
                  </td>
                  <td>
                    {fmt(m.load_percent, 0)}%
                    <div className="track">
                      <div
                        style={{
                          width: m.load_percent + "%",
                          background: color(c.id),
                        }}
                      />
                    </div>
                  </td>
                  <td>{fmt(m.throughput_mbps)}</td>
                  <td>{fmt(m.average_rsrp_dbm)}</td>
                  <td>{fmt(m.average_sinr_db)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
const pos = (d: Device) => fmt(d.x) + ", " + fmt(d.y);
const cellName = (d: Device) =>
  d.connected_base_station_id === null
    ? "Offline"
    : "gNB " + d.connected_base_station_id;
export function Inspector({ ue: d }: { ue: Device }) {
  const signals = Object.entries<number | null>({
    ...d.candidate_rsrp_dbm,
    ...(d.connected_base_station_id === null
      ? {}
      : { [d.connected_base_station_id]: d.serving_rsrp_dbm }),
  });
  return (
    <section className="inspector">
      <h2>
        <Smartphone />
        UE {d.id}{" "}
        <span style={{ color: color(d.connected_base_station_id) }}>
          {cellName(d)}
        </span>
        <small>Device inspector</small>
      </h2>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-4">
        {[
          ["RSRP", fmt(d.serving_rsrp_dbm) + " dBm"],
          ["SINR", fmt(d.metrics.sinr_db) + " dB"],
          ["Throughput", fmt(d.metrics.throughput_mbps) + " Mbps"],
          ["Est. latency", fmt(d.metrics.latency_ms) + " ms"],
        ].map(([label, value]) => (
          <div key={label}>
            {label}
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="px-4 pb-4">
        <div className="flex justify-between gap-2 flex-wrap mb-2">
          <span>Cell signals · RSRP</span>
          <span>Position ({pos(d)}) m</span>
        </div>
        {signals.map(([id, power]) => (
          <div className="signal" key={id}>
            <span>gNB {id}</span>
            <div className="track" title="Signal scale: −120 to −20 dBm">
              <div
                style={{
                  background: color(+id),
                  width:
                    Math.max(0, Math.min(100, (power ?? -120) + 120)) + "%",
                }}
              />
            </div>
            <span>{fmt(power)} dBm</span>
          </div>
        ))}
      </div>
    </section>
  );
}
export function Charts({ points }: { points: Feed["points"] }) {
  return (
    <section>
      <h2>
        <ChartNoAxesCombined />
        Network performance
        <small>Simulated seconds · {points.length} / 100 samples</small>
      </h2>
      <div className="grid sm:grid-cols-2 xl:grid-cols-4">
        {series.map(([key, label, unit, , ink]) => (
          <div className="chart" key={key}>
            <h3>
              {label} · {unit}
            </h3>
            {points.some((p) => p[key] !== null) ? (
              <ResponsiveContainer width="100%" height={155}>
                <AreaChart data={points} margin={{ right: 14, top: 10 }}>
                  <CartesianGrid vertical={false} stroke="#25364b" />
                  <XAxis
                    type="number"
                    domain={["dataMin", "dataMax"]}
                    dataKey="timestamp_s"
                    tickFormatter={(v) => Number(v.toPrecision(4)) + "s"}
                    minTickGap={24}
                  />
                  <YAxis
                    width={47}
                    domain={["auto", "auto"]}
                    tickFormatter={(v) => String(+v.toFixed(1))}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "#132339",
                      borderColor: "#344861",
                    }}
                    labelFormatter={(v) => v + " s"}
                    formatter={(v) => [
                      Number(v).toFixed(2) + " " + unit,
                      label,
                    ]}
                  />
                  <Area
                    type="linear"
                    dataKey={key}
                    isAnimationActive={false}
                    strokeWidth={2}
                    stroke={ink}
                    fill={ink}
                    fillOpacity={0.09}
                    dot={points.length === 1}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <p>No measurements available</p>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
export function Devices({
  devices,
  selected,
  select,
}: {
  devices: Device[];
  selected: number;
  select: (id: number) => void;
}) {
  return (
    <section>
      <h2>
        <UsersRound />
        User equipment<small>{devices.length} devices</small>
      </h2>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "UE",
                "Serving cell",
                "Position (m)",
                "RSRP (dBm)",
                "SINR (dB)",
                "Throughput (Mbps)",
                "Est. latency (ms)",
                "Status",
              ].map((t) => (
                <th key={t}>{t}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {devices.map((d) => (
              <tr
                key={d.id}
                className={selected === d.id ? "selected" : ""}
                onClick={() => select(d.id)}
              >
                <td>
                  <button className="link" aria-pressed={selected === d.id}>
                    UE {d.id}
                  </button>
                </td>
                <td style={{ color: color(d.connected_base_station_id) }}>
                  {cellName(d)}
                </td>
                <td>{pos(d)}</td>
                <td>{fmt(d.serving_rsrp_dbm)}</td>
                <td>{fmt(d.metrics.sinr_db)}</td>
                <td>{fmt(d.metrics.throughput_mbps)}</td>
                <td>{fmt(d.metrics.latency_ms)}</td>
                <td>
                  {d.connected_base_station_id === null ? (
                    "Disconnected"
                  ) : (
                    <span className="green">Connected</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
export function Events({ events }: { events: Handover[] }) {
  return (
    <section>
      <h2>
        <ArrowRightLeft />
        Handover log<small>Latest {events.length} events</small>
      </h2>
      {events.length ? (
        <div className="scroll max-h-80">
          <table>
            <thead>
              <tr>
                {[
                  "Time",
                  "UE",
                  "Source",
                  "Target",
                  "Source RSRP",
                  "Target RSRP",
                ].map((t) => (
                  <th key={t}>{t}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {events
                .slice()
                .reverse()
                .map((e) => (
                  <tr key={eventKey(e)}>
                    <td>{e.timestamp_s} s</td>
                    <td>UE {e.ue_id}</td>
                    <td>gNB {e.source_id}</td>
                    <td>gNB {e.target_id}</td>
                    <td>{fmt(e.source_rsrp_dbm)} dBm</td>
                    <td>{fmt(e.target_rsrp_dbm)} dBm</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="p-6 text-center">No handovers recorded in this run.</p>
      )}
    </section>
  );
}
