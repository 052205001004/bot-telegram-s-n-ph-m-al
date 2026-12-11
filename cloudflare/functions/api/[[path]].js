const JSON_HEADERS = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" };

function json(data, status) {
  return new Response(JSON.stringify(data), { status, headers: JSON_HEADERS });
}

export async function onRequest({ request, env }) {
  const url = new URL(request.url);
  const apiPath = url.pathname.replace(/\/+$/, "");
  if (!apiPath.startsWith("/api/") || apiPath === "/api/webhooks/sepay" || apiPath.startsWith("/api/webhooks/sepay/")) {
    return json({ error: "not_found" }, 404);
  }
  if (!["GET", "POST"].includes(request.method)) return json({ error: "method_not_allowed" }, 405);
  if (!env?.STOREFRONT_API || typeof env.STOREFRONT_API.fetch !== "function") {
    return json({ error: "api_unavailable" }, 503);
  }

  try {
    const response = await env.STOREFRONT_API.fetch(request);
    const headers = new Headers(response.headers);
    headers.set("cache-control", "no-store");
    headers.set("x-content-type-options", "nosniff");
    return new Response(response.body, { status: response.status, statusText: response.statusText, headers });
  } catch {
    return json({ error: "api_unavailable" }, 503);
  }
}
