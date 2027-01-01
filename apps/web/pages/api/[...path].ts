import type { NextApiRequest, NextApiResponse } from "next";

export const config = { api: { bodyParser: false } };

// Forward a fixed set of paths and headers. Never trust client forwarding headers.
export default async function proxy(req: NextApiRequest, res: NextApiResponse) {
  res.setHeader("Cache-Control", "private, no-store");
  res.setHeader("X-Robots-Tag", "noindex, nofollow");
  const route = req.url ?? "";
  if (!/^\/api\/(?:live|ready|v1\/(?:session|audits(?:\/[\w-]+(?:\/report)?)?))$/.test(route)) {
    return res.status(404).end();
  }
  const headers = new Headers({ "x-masteradin-peer": req.socket.remoteAddress ?? "" });
  for (const name of ["cookie", "origin", "idempotency-key", "content-type"]) {
    const value = req.headers[name];
    if (typeof value === "string") headers.set(name, value);
  }
  try {
    const chunks: Buffer[] = [];
    let length = 0;
    for await (const chunk of req) {
      length += chunk.length;
      if (length > 16384) return res.status(413).end();
      chunks.push(chunk);
    }
    const result = await fetch(`http://api:8000${route}`, {
      method: req.method,
      headers,
      body: length ? Buffer.concat(chunks).toString("utf8") : undefined,
      redirect: "error",
      cache: "no-store",
    });
    for (const name of ["content-type", "set-cookie", "retry-after", "x-request-id", "referrer-policy"]) {
      const value = result.headers.get(name);
      if (value) res.setHeader(name, value);
    }
    res.status(result.status).end(Buffer.from(await result.arrayBuffer()));
  } catch {
    res.status(503).end();
  }
}
