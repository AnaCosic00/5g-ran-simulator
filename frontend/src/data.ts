import type { Message, Network, Handover, Snapshot, Reading } from "./types";
export const fmt = (n: Reading, d = 1) => (n === null ? "—" : n.toFixed(d));
export const project = (x: number, y: number) => [40 + 4 * x, 420 - 4 * y];
export const eventKey = (e: Handover) =>
  [e.tick, e.ue_id, e.source_id, e.target_id].join("-");
export interface Feed {
  state: Message;
  points: (Network & { tick: number; timestamp_s: number })[];
  events: Handover[];
}
export function update(
  state: Message,
  previous?: Feed,
  snapshots: Snapshot[] = [],
  events: Handover[] = [],
): Feed {
  const { tick, timestamp_s, metrics } = state;
  const old = previous?.state;
  const reset =
    tick === 0 ||
    (!!old && (tick < old.tick || state.scenario !== old.scenario));
  const points = reset
    ? []
    : (previous?.points ??
      snapshots.map((s) => ({
        ...s.network,
        tick: s.tick,
        timestamp_s: s.timestamp_s,
      })));
  const entries = reset ? [] : (previous?.events ?? events);
  const unique = new Map(
    [...entries, ...state.new_handovers]
      .filter((e) => e.tick <= tick)
      .map((e) => [eventKey(e), e]),
  );
  return {
    state,
    points: [
      ...points.filter((p) => p.tick < tick),
      { ...metrics, tick, timestamp_s },
    ].slice(-100),
    events: [...unique.values()].slice(-1000),
  };
}
