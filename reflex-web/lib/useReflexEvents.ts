"use client";

import { useEffect, useRef, useState } from "react";
import { apiBase, resolveWsUrl, usesReflexProxy } from "@/lib/api";
import { isDemoMode, subscribeDemo } from "@/lib/demo";
import type { WsEnvelope } from "@/lib/types";

export function useReflexEvents(onEvent?: (ev: WsEnvelope) => void) {
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<WsEnvelope | null>(null);
  const handler = useRef(onEvent);
  handler.current = onEvent;

  useEffect(() => {
    if (isDemoMode()) {
      setConnected(true);
      return subscribeDemo((ev) => {
        setLastEvent(ev);
        handler.current?.(ev);
      });
    }

    let ws: WebSocket | null = null;
    let closed = false;
    let retry: ReturnType<typeof setTimeout> | null = null;

    const connect = async () => {
      if (closed) return;
      let url = await resolveWsUrl();
      if (closed) return;
      if (usesReflexProxy()) {
        try {
          const tokRes = await fetch(`${apiBase()}/api/events/ws-token`, { cache: "no-store" });
          if (!tokRes.ok) {
            if (!closed) retry = setTimeout(() => void connect(), 2000);
            return;
          }
          const body = (await tokRes.json()) as { token?: string };
          if (!body.token) {
            if (!closed) retry = setTimeout(() => void connect(), 2000);
            return;
          }
          url = `${url}?token=${encodeURIComponent(body.token)}`;
        } catch {
          if (!closed) retry = setTimeout(() => void connect(), 2000);
          return;
        }
      }
      ws = new WebSocket(url);
      ws.onopen = () => setConnected(true);
      ws.onclose = () => {
        setConnected(false);
        if (!closed) retry = setTimeout(() => void connect(), 2000);
      };
      ws.onerror = () => ws?.close();
      ws.onmessage = (msg) => {
        try {
          const data = JSON.parse(msg.data) as WsEnvelope;
          setLastEvent(data);
          handler.current?.(data);
        } catch {
          // ignore non-json
        }
      };
    };

    void connect();
    return () => {
      closed = true;
      if (retry) clearTimeout(retry);
      ws?.close();
    };
  }, []);

  return { connected, lastEvent };
}
