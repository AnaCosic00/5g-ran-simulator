import { useEffect, useRef, useState } from "react";
import { history, send, socketUrl } from "../api";
import { update, type Feed } from "../data";
import type { Command, Message } from "../types";

export function useSimulation() {
  const [feed, setFeed] = useState<Feed>();
  const [connection, setConnection] = useState<
    "Connecting" | "Connected" | "Disconnected"
  >("Connecting");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => {
    let disposed = false,
      attempt = 0,
      timer: number,
      ws: WebSocket | undefined;
    let recovery: AbortController | undefined;
    function retry() {
      if (disposed) return;
      setConnection("Disconnected");
      timer = window.setTimeout(
        connect,
        Math.min(10000, 500 * 2 ** Math.min(attempt++, 5)),
      );
    }
    function connect() {
      if (disposed) return;
      try {
        ws = new WebSocket(socketUrl);
      } catch {
        setError("Check VITE_WS_URL");
        retry();
        return;
      }
      const socket = ws;
      const controller = new AbortController();
      recovery = controller;
      let current: Feed | undefined;
      let queued: Message[] = [];
      socket.onclose = () => {
        controller.abort();
        retry();
      };
      socket.onerror = () => socket.close();
      socket.onmessage = async (event) => {
        try {
          const message: Message = JSON.parse(event.data);
          if (message.type !== "state") return;
          if (current) {
            current = update(message, current);
            setFeed(current);
            return;
          }
          // Buffer live ticks while recovering history. An intervening reset clears both lists.
          queued.push(message);
          if (queued.length > 1) return;
          const [points, events] = await history(
            AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]),
          );
          if (controller.signal.aborted || disposed) return;
          current = update(message, undefined, points, events);
          for (const next of queued.slice(1)) current = update(next, current);
          queued = [];
          attempt = 0;
          setFeed(current);
          setError("");
          setConnection("Connected");
        } catch (err) {
          if (!disposed && !controller.signal.aborted) {
            setError("Recovery failed: " + String(err));
            socket.close();
          }
        }
      };
    }
    // Defer opening until StrictMode's setup/cleanup probe has completed.
    timer = window.setTimeout(connect, 0);
    return () => {
      disposed = true;
      clearTimeout(timer);
      recovery?.abort();
      pending.current?.abort();
      if (ws) {
        ws.onclose = ws.onerror = ws.onmessage = null;
        ws.close();
      }
    };
  }, []);
  async function control(command: Command) {
    if (pending.current || connection !== "Connected") return false;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError("");
    try {
      await send(
        command,
        AbortSignal.any([controller.signal, AbortSignal.timeout(10000)]),
      );
      return true;
    } catch (err) {
      setError(String(err));
      return false;
    } finally {
      pending.current = null;
      setBusy(false);
    }
  }
  return { feed, connection, error, busy, control };
}
