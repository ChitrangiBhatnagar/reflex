import { NextResponse } from "next/server";

function withEventsPath(raw: string): string {
  const trimmed = raw.replace(/\/$/, "");
  return trimmed.endsWith("/ws/events") ? trimmed : `${trimmed}/ws/events`;
}

export async function GET() {
  const ws =
    process.env.REFLEX_PUBLIC_WS_URL ||
    process.env.NEXT_PUBLIC_WS_URL ||
    "ws://127.0.0.1:8080";
  return NextResponse.json({
    wsUrl: withEventsPath(ws),
    demoMode: process.env.NEXT_PUBLIC_DEMO_MODE === "true",
  });
}
