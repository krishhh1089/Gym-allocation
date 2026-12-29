"""Run inside the isolated identity container. Never creates an HTTP login bypass."""

from app.main import *
from collections import Counter
import statistics, sys

assert env.get("TEST_RUN") == "isolated"
run = uid()[:8]
n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
api = httpx.AsyncClient(
    base_url="http://gateway:8000",
    timeout=95,
    limits=httpx.Limits(max_connections=1100),
)


async def account(d, role, index):
    email = f"test-{run}-{index}@srmap.edu.in"
    u = await add(d, "user", dict(email=email, role=role, active=True), email)
    response = await issue(d, u)
    token = "; ".join(
        v.split(";")[0] for v in response.headers.getlist("set-cookie")[:2]
    )
    return dict(origin=origin, cookie=token), u


async def req(user, path, body=None, expected=200, method=None, key=None):
    headers = user[0].copy()
    if key:
        headers["idempotency-key"] = key
    result = await api.request(
        method or ("POST" if body is not None else "GET"),
        "/" + path,
        json=body,
        headers=headers,
    )
    assert result.status_code == expected, (path, result.status_code, result.text[:160])
    return result.json() if result.content else None


async def worker_job(name, job):
    response = await api.post(
        f"http://{name}:8000/internal/{job}",
        headers={"x-service": "worker." + env["QA_WORKER_TOKEN"]},
    )
    response.raise_for_status()


async def main():
    async with Session.begin() as d:
        admin = await account(d, "SUPER_ADMIN", "admin")
        trainer = await account(d, "TRAINER", "trainer")
        students = [await account(d, "STUDENT", i) for i in range(n)]
    print("Provisioned", n)
    await req(students[0], "users", expected=403)
    await req(students[0], "internal/export", expected=404)
    await req(admin, "auth/me")
    await req(admin, "auth/callback?code=invalid&state=invalid", expected=403)
    for start in range(0, n, 8):
        await asyncio.gather(
            *(
                req(
                    admin,
                    "students",
                    dict(
                        email=s[1].key,
                        registration=s[1].id,
                        name="QA",
                        department="Test",
                        programme="Test",
                        year=1,
                        semester=1,
                    ),
                )
                for s in students[start : start + 8]
            )
        )
    gym = await req(
        admin,
        "gyms",
        dict(
            name="QA " + run,
            location="Test",
            opens="00:00",
            closes="23:59",
            days=list(range(7)),
        ),
    )
    slot = await req(
        admin,
        "slots",
        dict(
            gym=gym["id"],
            start="00:00",
            end="23:59",
            capacity=3,
            trainers=[trainer[1].id],
            days=list(range(7)),
        ),
    )
    w = await req(
        admin,
        "windows",
        dict(
            slot=slot["id"],
            seats=3,
            opens=(now() - timedelta(hours=1)).isoformat(),
            closes=(now() + timedelta(hours=1)).isoformat(),
            expires=(now() + timedelta(days=3)).isoformat(),
        ),
    )
    path = "allocations?window=" + w["id"]
    keys = [uid() for s in students]
    retries=Counter()

    async def attempt(i):
        t = time.monotonic()
        try:
            try:
                r = await req(students[i], path, {}, key=keys[i])
            except httpx.TransportError as exc:
                retries[type(exc).__name__]+=1
                await asyncio.sleep(0.3)
                r = await req(students[i], path, {}, key=keys[i])
        except Exception as e:
            r = {"status": "ERROR", "detail": type(e).__name__+str(e)[:100]}
        return time.monotonic() - t, r

    t = time.monotonic()
    answers = await asyncio.gather(*(attempt(i) for i in range(n)))
    duration = time.monotonic() - t
    times = sorted(a[0] for a in answers)
    booked = [a[1] for a in answers]
    ordered = sorted([r for r in booked if "seq" in r], key=lambda r: r["seq"])
    counts = Counter(r["status"] for r in booked)
    errors = [r for r in booked if r["status"] == "ERROR"]
    violations = sum(
        (i < 3) != (r["status"] == "ACTIVE") for i, r in enumerate(ordered)
    )
    print(
        json.dumps(
            dict(
                requests=n,
                transport_retries=retries,
                counts=counts,
                average_s=statistics.mean(times),
                p95_s=times[int(0.95 * n) - 1],
                requests_per_s=n / duration,
                overbooking=max(0, counts["ACTIVE"] - 3),
                ordering_violations=violations,
                errors=errors[:1],
            )
        )
    )
    assert not errors and not violations and counts["ACTIVE"] == 3
    assert (await req(students[0], path, {}, key=keys[0]))["id"] == booked[0]["id"]
    by_id = {s[1].id: s for s in students}
    first = by_id[ordered[0]["owner"]]
    await req(first, path, {}, expected=409, key=uid())

    async def cancel(m):
        return await req(by_id[m["owner"]], "allocations/" + m["id"] + "/cancel", {})

    await asyncio.gather(cancel(ordered[1]), cancel(ordered[2]))
    for m in ordered[3:5]:
        assert (await req(by_id[m["owner"]], "allocations"))[0]["status"] == "ACTIVE"
    await worker_job("attendance", "tick")
    session = next(s for s in await req(trainer, "sessions") if s["slot"] == slot["id"])
    base = "sessions/" + session["id"]
    await req(trainer, base + "/open", {})
    token = await req(first, "allocations/" + ordered[0]["id"] + "/pass", {})
    await req(trainer, base + "/scan", token)
    await req(trainer, base + "/scan", token, expected=403)
    token = await req(first, "allocations/" + ordered[0]["id"] + "/pass", {})
    await req(trainer, base + "/scan", token, expected=409)
    assert len((await req(first, "attendance"))["ledger"]) == 1
    ticket = await req(
        first, "complaints", dict(category="Safety", description="Test issue")
    )
    for state in ("UNDER_REVIEW", "IN_PROGRESS", "RESOLVED", "CLOSED"):
        await req(
            admin,
            "complaints/" + ticket["id"] + "?status=" + state + "&reason=QA",
            {},
            method="PATCH",
        )
    await worker_job("complaint", "deliver")
    assert await req(first, "notifications")
    report = await req(admin, "reports", {"kind": "roster"})
    await worker_job("report", "tick")
    assert (await req(admin, "reports"))[0]["status"] == "READY"
    await req(first, "auth/logout", {})
    await req(first, "allocations", expected=401)
    print("Workflow passed")


asyncio.run(main())
