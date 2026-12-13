import type { Command, Handover, Snapshot, State, Status } from "./types";
const base = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api"
).replace(/\/$/, "");
export const socketUrl =
  import.meta.env.VITE_WS_URL || "ws://127.0.0.1:8000/ws/simulation";
async function request<T>(path: string, options: RequestInit): Promise<T> {
  const response = await fetch(base + path, options);
  const data = await response.json();
  if (!response.ok)
    throw Error(
      Array.isArray(data.detail)
        ? data.detail
            .map(
              (e: { loc: string[]; msg: string }) =>
                e.loc.join(".") + " " + e.msg,
            )
            .join("; ")
        : data.detail || response.statusText,
    );
  return data;
}
export const history = (signal: AbortSignal) =>
  Promise.all([
    request<Snapshot[]>("/metrics/history?limit=100", { signal }),
    request<Handover[]>("/handovers?limit=1000", { signal }),
  ]);
export const send = ({ action, body }: Command, signal: AbortSignal) =>
  request<State | Status>("/simulation/" + action, {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
