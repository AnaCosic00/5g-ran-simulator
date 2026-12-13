// Windows smoke test. Use a separate backend so the user's run stays untouched.
import { spawn } from "node:child_process";
import { chromium } from "playwright-core";
import { createServer } from "vite";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { setTimeout as delay } from "node:timers/promises";
const base = "http://127.0.0.1:18008/api";
process.env.VITE_API_URL = base;
process.env.VITE_WS_URL = "ws://127.0.0.1:18008/ws/simulation";
const simulation = spawn(
  ".venv/Scripts/python.exe",
  [
    "-m",
    "uvicorn",
    "backend.main:app",
    "--port",
    "18008",
    "--log-level",
    "error",
  ],
  { cwd: "..", windowsHide: true, stdio: "inherit" },
);
let server, browser;
try {
  server = await createServer({
    server: { host: "127.0.0.1", port: 5173, strictPort: true },
  });
  await server.listen();
  browser = await chromium.launch({ channel: "msedge", headless: true });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
  });
  const errors = [];
  await page.addInitScript(() => {
    const Native = window.WebSocket;
    window.WebSocket = class extends Native {
      constructor(...args) {
        super(...args);
        if (this.url.endsWith("/ws/simulation")) window.monitorSocket = this;
      }
    };
  });
  page.on("pageerror", (err) => errors.push(err.message));
  page.setDefaultTimeout(7000);
  await mkdir("test-results", { recursive: true });
  for (let i = 0; i < 60; i++) {
    if (simulation.exitCode !== null)
      throw Error("Isolated backend did not start");
    if (
      await fetch(base + "/health")
        .then((r) => r.ok)
        .catch(() => false)
    )
      break;
    await delay(100);
  }
  await page.goto("http://127.0.0.1:5173");
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  const status = async () =>
    await (await fetch(base + "/simulation/status")).json();
  await page.getByText("WebSocket connected").waitFor();
  await page.screenshot({ path: "test-results/desktop.png" });
  await click("Select UE 3");
  await click("Step");
  await page
    .locator(".status b")
    .first()
    .getByText("1", { exact: true })
    .waitFor();
  await click("Configure");
  await page.getByLabel("Time step (s)", { exact: true }).fill("0.5");
  await click("Apply & reset");
  await page.locator("dialog").waitFor({ state: "hidden" });
  assert.equal(
    (await (await fetch(base + "/simulation/state")).json()).config.time_step,
    0.5,
  );
  await page.getByLabel("Scenario").selectOption("demo");
  await page.getByText("2 cells").waitFor();
  await page.getByLabel("Interval").selectOption("0.1");
  await click("Start");
  await page.getByText("Latest 1 events").waitFor();
  await click("Pause");
  await page.getByText("paused", { exact: true }).waitFor();
  assert.equal((await status()).status, "paused");
  await page.evaluate(() => window.monitorSocket.close());
  await page.getByText("WebSocket disconnected").waitFor();
  await page.getByText("WebSocket connected").waitFor();
  assert.equal((await status()).connected_clients, 1);
  assert.equal(
    await page.locator("section").last().locator("tbody tr").count(),
    1,
  );
  await click("Resume");
  await page.getByText("running", { exact: true }).waitFor();
  await click("Reset");
  await page.getByText("stopped", { exact: true }).waitFor();
  assert.equal((await status()).tick, 0);
  await page.getByText("No handovers recorded in this run.").waitFor();
  await page.getByLabel("Scenario").selectOption("default");
  await page.getByText("3 cells").waitFor();
  await page.setViewportSize({ width: 375, height: 812 });
  await page.screenshot({ path: "test-results/mobile.png", fullPage: true });
  assert.equal(
    await page.evaluate(() => document.documentElement.scrollWidth),
    375,
  );
  assert.equal((await status()).connected_clients, 1);
  assert.deepEqual(errors, []);
  console.log("Edge dashboard smoke test passed");
} finally {
  await browser?.close();
  await server?.close();
  simulation.kill();
}
