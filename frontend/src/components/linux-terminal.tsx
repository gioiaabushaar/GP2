"use client";

import "@xterm/xterm/css/xterm.css";

import { useEffect, useRef, useState } from "react";
import { Button, Notice } from "@/components/ui";
import { tokenStore } from "@/lib/api";

/** A shell inside the student's own Linux lab container. Remount (change `key`) per session. */
export function LinuxTerminal({
  sessionId,
  onClosed,
}: {
  sessionId: number;
  onClosed: () => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const closed = useRef(onClosed);
  const [attempt, setAttempt] = useState(0);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    closed.current = onClosed;
  }, [onClosed]);

  useEffect(() => {
    let cancelled = false;
    let dispose = () => {};

    async function open() {
      // xterm.js needs the browser, so it is loaded here and never on the server.
      const [{ Terminal }, { FitAddon }] = await Promise.all([
        import("@xterm/xterm"),
        import("@xterm/addon-fit"),
      ]);
      if (cancelled || !host.current) return;

      const terminal = new Terminal({
        cursorBlink: true,
        fontSize: 14,
        theme: { background: "#05080f" },
      });
      const fit = new FitAddon();
      terminal.loadAddon(fit);
      terminal.open(host.current);
      fit.fit();

      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      const socket = new WebSocket(
        `${scheme}://${window.location.host}/api/linux-labs/${sessionId}/terminal`
      );
      socket.binaryType = "arraybuffer";

      const send = (message: object) => {
        if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
      };
      const sendSize = () => send({ type: "resize", cols: terminal.cols, rows: terminal.rows });

      socket.onopen = () => {
        // The token goes in the first message so it never appears in a URL or access log.
        send({ type: "auth", token: tokenStore.get() ?? "" });
        sendSize();
        terminal.focus();
      };
      socket.onmessage = (event: MessageEvent<ArrayBuffer>) =>
        terminal.write(new Uint8Array(event.data));
      socket.onclose = (event) => {
        if (cancelled) return;
        setProblem(event.reason || "The terminal connection was lost.");
        closed.current();
      };

      terminal.onData((data) => send({ type: "input", data }));
      terminal.onResize(sendSize);
      const observer = new ResizeObserver(() => fit.fit());
      observer.observe(host.current);

      dispose = () => {
        observer.disconnect();
        socket.close();
        terminal.dispose();
      };
    }

    open().catch(() => {
      if (!cancelled) setProblem("The terminal could not be loaded.");
    });

    return () => {
      cancelled = true;
      dispose();
    };
  }, [sessionId, attempt]);

  return (
    <div className="space-y-3">
      <div
        ref={host}
        aria-label="Linux lab terminal"
        className="h-80 overflow-hidden rounded-lg border border-line bg-[#05080f] p-2"
      />
      {problem && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Notice tone="warn">{problem}</Notice>
          <Button
            variant="secondary"
            onClick={() => {
              setProblem(null);
              setAttempt((n) => n + 1);
            }}
          >
            Reconnect
          </Button>
        </div>
      )}
    </div>
  );
}
