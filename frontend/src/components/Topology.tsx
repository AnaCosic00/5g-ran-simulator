import { useEffect, useState } from "react";
import { Network, RadioTower } from "lucide-react";
import { project, fmt } from "../data";
import type { Message, Reading } from "../types";
export const color = (id: Reading) =>
  id === null ? "#ff8b89" : ["#56aaff", "#34d9ac", "#b192ff"][(id - 1) % 3];
const ticks = Array.from({ length: 11 }, (_, i) => i * 10);
function labelPositions(state: Message) {
  const occupied = state.base_stations.map((c) => {
    const [x, y] = project(c.x, c.y);
    return { x, y: y - 8, w: 24, h: 29 };
  });
  for (const device of state.devices) {
    const [x, y] = project(device.x, device.y);
    occupied.push({ x, y, w: 10, h: 10 });
  }
  return state.devices.map((d) => {
    const [x, y] = project(d.x, d.y);
    for (const [dx, dy] of [
      [30, 0],
      [-30, 0],
      [0, 20],
      [0, -20],
      [28, 18],
      [-28, -18],
      [28, -18],
      [-28, 18],
    ]) {
      const cx = x + dx,
        cy = y + dy;
      if (
        cx < 56 ||
        cx > 448 ||
        cy < 10 ||
        cy > 418 ||
        occupied.some(
          (b) => Math.abs(cx - b.x) < b.w + 17 && Math.abs(cy - b.y) < b.h + 7,
        )
      )
        continue;
      occupied.push({ x: cx, y: cy, w: 17, h: 7 });
      return [dx, dy + 4];
    }
    return [0, 20];
  });
}
export function Topology({
  state,
  selected,
  select,
}: {
  state: Message;
  selected: number;
  select: (id: number) => void;
}) {
  const [flash, setFlash] = useState<number[]>([]);
  const [hover, setHover] = useState<number>();
  useEffect(() => {
    if (state.new_handovers.length)
      setFlash(state.new_handovers.map((e) => e.ue_id));
    else if (!state.tick) setFlash([]);
  }, [state]);
  useEffect(() => {
    if (flash.length) {
      const timer = setTimeout(() => setFlash([]), 1200);
      return () => clearTimeout(timer);
    }
  }, [flash]);
  const active = state.devices.find((d) => d.id === hover);
  const labels = labelPositions(state);
  return (
    <section className="topology">
      <h2>
        <Network />
        Network topology<small>100 × 100 m</small>
      </h2>
      <div className="plot">
        <svg
          viewBox="0 0 480 458"
          role="group"
          aria-label="Network coordinates in meters, origin bottom left"
        >
          <rect x="40" y="20" width="400" height="400" fill="#0b1a2e" />
          {ticks.map((t) => (
            <g key={t} fill="#95a9c5" fontSize="11" textAnchor="middle">
              <path
                d={`M40 ${420 - t * 4}h400 M${40 + t * 4} 20v400`}
                stroke="#20344e"
                strokeDasharray={t % 20 ? "3 4" : undefined}
              />
              {t % 20 === 0 && (
                <>
                  <text x="21" y={424 - t * 4}>
                    {t}
                  </text>
                  <text x={40 + t * 4} y="441">
                    {t}
                  </text>
                </>
              )}
            </g>
          ))}
          {state.devices.map((d) => {
            const cell = state.base_stations.find(
              (c) => c.id === d.connected_base_station_id,
            );
            if (!cell) return null;
            const [x, y] = project(d.x, d.y),
              [cx, cy] = project(cell.x, cell.y);
            return (
              <line
                key={d.id}
                x1={x}
                y1={y}
                x2={cx}
                y2={cy}
                stroke={color(cell.id)}
                strokeWidth={selected === d.id ? 2 : 1.3}
                opacity={selected === d.id ? 1 : 0.64}
                strokeDasharray={selected === d.id ? undefined : "5 3"}
              />
            );
          })}
          {state.base_stations.map((c) => {
            const [x, y] = project(c.x, c.y),
              ink = color(c.id);
            return (
              <g key={c.id} transform={`translate(${x},${y})`}>
                <title>
                  gNodeB {c.id} · ({c.x}, {c.y}) m ·{" "}
                  {fmt(c.metrics.load_percent)}% load
                </title>
                <circle r="19" fill={ink} opacity=".16" />
                <circle r="14" fill="#102037" stroke={ink} />
                <RadioTower x={-10} y={-10} size={20} color={ink} />
                <text textAnchor="middle" y={-24} fill={ink}>
                  gNB {c.id}
                </text>
              </g>
            );
          })}
          {state.devices.map((d, index) => {
            const [x, y] = project(d.x, d.y),
              ink = color(d.connected_base_station_id);
            return (
              <g
                key={d.id}
                role="button"
                tabIndex={0}
                aria-label={"Select UE " + d.id}
                aria-pressed={selected === d.id}
                onFocus={() => setHover(d.id)}
                onBlur={() => setHover(undefined)}
                onMouseEnter={() => setHover(d.id)}
                onMouseLeave={() => setHover(undefined)}
                onClick={() => select(d.id)}
                onKeyDown={(e) => {
                  if (["Enter", " "].includes(e.key)) {
                    e.preventDefault();
                    select(d.id);
                  }
                }}
                transform={`translate(${x},${y})`}
              >
                <circle
                  r="11"
                  fill="transparent"
                  stroke={selected === d.id ? "white" : "none"}
                />
                {flash.includes(d.id) && (
                  <circle r="22" stroke="#ffd166" strokeWidth="3" fill="none" />
                )}
                <circle r="5.6" fill={ink} stroke="#071220" strokeWidth="1.5" />
                <text
                  fontSize="11"
                  x={labels[index][0]}
                  y={labels[index][1]}
                  textAnchor="middle"
                  fill="#deebff"
                >
                  UE {d.id}
                </text>
              </g>
            );
          })}
        </svg>
        {active && (
          <div className="tip">
            UE {active.id} · ({fmt(active.x)}, {fmt(active.y)}) m ·{" "}
            {fmt(active.serving_rsrp_dbm)} dBm
          </div>
        )}
      </div>
      <div className="legend">
        {state.base_stations.map((c) => (
          <span key={c.id}>
            <i style={{ background: color(c.id) }} />
            gNB {c.id}
          </span>
        ))}
        <span>
          <i style={{ background: color(null) }} />
          Disconnected
        </span>
      </div>
    </section>
  );
}
