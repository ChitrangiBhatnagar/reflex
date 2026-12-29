import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";

function gatewayBase(): string {
  return (process.env.GATEWAY_URL || "http://gateway:8000").replace(/\/$/, "");
}

async function proxy(req: NextRequest, path: string[]): Promise<Response> {
  const url = `${gatewayBase()}/api/${path.join("/")}${req.nextUrl.search}`;
  const headers = new Headers();
  const auth = req.headers.get("authorization");
  if (auth) headers.set("authorization", auth);
  headers.set("content-type", req.headers.get("content-type") || "application/json");
  const init: RequestInit = { method: req.method, headers };
  if (req.method !== "GET" && req.method !== "HEAD") {
    init.body = await req.text();
  }
  let upstream: Response;
  try {
    upstream = await fetch(url, init);
  } catch (err) {
    const detail = err instanceof Error ? err.message : "gateway unreachable";
    return Response.json({ detail: `Shop cannot reach the mesh: ${detail}` }, { status: 502 });
  }
  const body = await upstream.text();
  return new Response(body, {
    status: upstream.status,
    headers: {
      "content-type": upstream.headers.get("content-type") || "application/json",
    },
  });
}

export async function GET(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  return proxy(req, path);
}

export async function POST(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  return proxy(req, path);
}
