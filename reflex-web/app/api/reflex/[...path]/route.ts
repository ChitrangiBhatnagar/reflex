import { NextRequest, NextResponse } from "next/server";
import {
  filterUpstreamResponseHeaders,
  isAllowedProxyPath,
  normalizeProxyPath,
} from "@/lib/proxyPolicy";

const upstream = (process.env.REFLEX_API_URL || "http://127.0.0.1:8080").replace(/\/$/, "");
const apiKey = process.env.REFLEX_API_KEY || "";

async function proxy(req: NextRequest, segments: string[]): Promise<NextResponse> {
  const path = normalizeProxyPath(segments);
  if (!isAllowedProxyPath(path)) {
    return NextResponse.json({ detail: "proxy path not allowed" }, { status: 403 });
  }

  const url = `${upstream}/${path}${req.nextUrl.search}`;

  const headers = new Headers();
  const contentType = req.headers.get("content-type");
  if (contentType) {
    headers.set("content-type", contentType);
  }
  if (apiKey) {
    headers.set("X-Reflex-Api-Key", apiKey);
  }

  const init: RequestInit = {
    method: req.method,
    headers,
    cache: "no-store",
  };
  if (req.method !== "GET" && req.method !== "HEAD") {
    init.body = await req.text();
  }

  const res = await fetch(url, init);
  const body = await res.arrayBuffer();
  const outHeaders = filterUpstreamResponseHeaders(res.headers);
  return new NextResponse(body, {
    status: res.status,
    headers: outHeaders,
  });
}

type RouteContext = { params: Promise<{ path: string[] }> };

export async function GET(req: NextRequest, context: RouteContext) {
  const { path } = await context.params;
  return proxy(req, path);
}

export async function POST(req: NextRequest, context: RouteContext) {
  const { path } = await context.params;
  return proxy(req, path);
}

export async function PATCH(req: NextRequest, context: RouteContext) {
  const { path } = await context.params;
  return proxy(req, path);
}

export async function DELETE(req: NextRequest, context: RouteContext) {
  const { path } = await context.params;
  return proxy(req, path);
}