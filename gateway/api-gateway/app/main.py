import os, re, time, json, uuid, httpx, asyncio
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ["ORIGIN"]],
    allow_credentials=True,
    allow_headers=["content-type", "idempotency-key"],
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
)
cache = Redis(host="redis", password=os.environ["CACHE_PASSWORD"], socket_timeout=3)
pool = httpx.AsyncClient(
    timeout=65, limits=httpx.Limits(max_connections=140, max_keepalive_connections=60)
)
routes = {
    "identity": "auth users",
    "student": "students",
    "slot": "slots gyms",
    "allocation": "windows allocations reviews",
    "attendance": "sessions attendance leave policy",
    "notification": "notifications announcements templates",
    "complaint": "complaints",
    "report": "reports",
}
targets = {k: s for s, paths in routes.items() for k in paths.split()}


@app.get("/health")
async def health():
    return {"alive": True}


@app.get("/ready")
async def ready():
    async def probe(service):
        try:
            r = await pool.send(httpx.Request("GET", f"http://{service}:8000/ready"))
            return r.is_success
        except httpx.HTTPError:
            return False

    checks = await asyncio.wait_for(
        asyncio.gather(*(probe(s) for s in routes)), timeout=3
    )
    states = dict(zip(routes, checks))
    states["redis"] = await cache.ping()
    return JSONResponse(states, 200 if all(states.values()) else 503)


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def forward(path: str, r: Request):
    rid = str(uuid.uuid4())
    start = time.monotonic()
    target = targets.get(path.split("/")[0])

    def error(status, detail):
        return JSONResponse({"detail": detail, "request": rid}, status)

    if not target or not re.fullmatch(r"[a-zA-Z0-9_/-]+", path):
        return error(404, "Unknown route")
    peer = r.client.host
    # Only trust the proxy that overwrites the address on the private network.
    if r.headers.get("x-real-ip"):
        import socket, ipaddress

        try:
            upstream = await asyncio.get_running_loop().getaddrinfo(
                "frontend", 8080, family=socket.AF_INET
            )
            if any(item[4][0] == peer for item in upstream):
                peer = str(ipaddress.ip_address(r.headers["x-real-ip"]))
        except (OSError, ValueError):
            pass
    bucket = "login" if path in ("auth/login", "auth/callback") else "api"
    key = f"limit:{peer}:{bucket}:{int(time.time() / 60)}"
    if await cache.incr(key) == 1:
        await cache.expire(key, 65)
    if int(await cache.get(key) or 0) > (40 if bucket == "login" else 3000):
        return error(429, "Request limit exceeded")
    body = bytearray()
    async for b in r.stream():
        body.extend(b)
        if len(body) > 2500000:
            return error(413, "File too large")
    headers = {
        k: v
        for k, v in r.headers.items()
        if k in ["cookie", "origin", "content-type", "idempotency-key", "x-reason"]
    }
    if target != "identity":
        headers["cookie"] = "access=" + r.cookies.get("access", "")
    headers["x-request-id"] = rid
    try:
        # Explicit requests never merge cookies from other browser sessions.
        request = httpx.Request(
            r.method,
            f"http://{target}:8000/{path}",
            params=r.query_params,
            headers=headers,
            content=bytes(body),
        )
        result = await pool.send(request)
    except httpx.HTTPError:
        return error(502, "Service unavailable")
    print(
        json.dumps(
            dict(
                request=rid,
                service=target,
                status=result.status_code,
                ms=round(1000 * (time.monotonic() - start)),
            )
        )
    )
    if result.status_code >= 500:
        return error(502, "Service unavailable")
    response = Response(
        result.content,
        result.status_code,
        headers={"X-Request-ID": rid, "Cache-Control": "no-store"},
    )
    for k, v in result.headers.multi_items():
        if k in ("set-cookie", "content-disposition", "content-type", "location"):
            response.headers.append(k, v)
    return response
