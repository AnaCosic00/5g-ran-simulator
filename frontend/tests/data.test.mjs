import test from "node:test";
import assert from "node:assert/strict";
import { update, project, fmt } from "../src/data.ts";
const event = { tick: 8, ue_id: 1, source_id: 1, target_id: 2 };
const frame = (tick) => ({
  tick,
  timestamp_s: tick / 2,
  scenario: "demo",
  metrics: { total_handovers: Number(tick >= 8) },
  new_handovers: tick === 8 ? [event] : [],
});
test("Cartesian map flips vertical axis", () => {
  assert.deepEqual(project(0, 0), [40, 420]);
  assert.deepEqual(project(100, 100), [440, 20]);
});
test("missing measurements differ from zero", () => {
  assert.equal(fmt(null), "—");
  assert.equal(fmt(0), "0.0");
});
test("live handover deltas and reconnect history do not duplicate", () => {
  let feed = update(frame(8), undefined, [], [event]);
  feed = update(frame(8), feed);
  assert.equal(feed.events.length, 1);
  assert.equal(feed.points.length, 1);
});
test("reset drops previous samples and handovers", () => {
  const feed = update(frame(0), update(frame(8)));
  assert.deepEqual(feed.events, []);
  assert.deepEqual(
    feed.points.map((p) => p.tick),
    [0],
  );
});
test("last 100 unique ticks in simulated time", () => {
  let feed = update(frame(0));
  for (let i = 1; i <= 121; i++) feed = update(frame(i), feed);
  assert.equal(feed.points.length, 100);
  assert.equal(feed.points[0].timestamp_s, 11);
});
