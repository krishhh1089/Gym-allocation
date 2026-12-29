from common.core import *
from typing import Literal


class Policy(BaseModel):
    PRESENT: int = 5
    GRACE: int = 2
    LATE: int = 0
    ABSENT: int = -10
    EXCUSED: Literal[0] = 0
    cutoff: int = Field(0, ge=0)
    grace: int = Field(10, ge=0)
    days: int = Field(30, ge=1)
    minimum: int = Field(5, ge=1)
    threshold: float = 1
    appeal_days: int = Field(7, ge=1)


async def policy(d):
    versions = await rows(d, "policy")
    return (
        versions[-1].view() if versions else dict(Policy().model_dump(), id="default")
    )


@app.get("/policy")
async def current(u=U, d=D):
    return await policy(d)


@app.post("/policy")
async def configure(x: Policy, u=A, d=D):
    check(x.grace >= x.cutoff, "Invalid grace period", 422)
    return (await add(d, "policy", x.model_dump())).view()


async def post(d, s, m, event, method, trainer, reason):
    key = s.id + ":" + m["id"]
    record = await find(d, "record", key)
    p = s.data["policy"]
    previous = record.data["points"] if record else 0
    data = dict(
        allocation=m["id"],
        slot=s.data["slot"],
        scheduled=s.data["start"],
        event=event,
        points=p[event],
        trainer=trainer,
        method=method,
        reason=reason,
    )
    if record:
        check(method == "CORRECTION", "ALREADY_CHECKED_IN", 409)
        if event == record.data["event"]:
            return record.view()
        record.change(**data)
    else:
        record = await add(
            d,
            "record",
            dict(
                data, arrival=now().isoformat() if method in ("QR", "MANUAL") else None
            ),
            key,
            m["owner"],
            s.id,
        )
    delta = p[event] - previous
    version = len(await rows(d, "ledger", parent=record.id))
    idem = record.id + ":" + str(version)
    await add(
        d,
        "ledger",
        dict(data, points=delta, policy=p["id"], idempotency=idem),
        idem,
        m["owner"],
        record.id,
    )
    await notify(d, m["owner"], f"{event}: {delta:+} points")
    return record.view()


def scheduled(s):
    return (
        s["active"]
        and now().weekday() in s["days"]
        and str(now().date()) not in s["closures"]
    )


async def ensure(d, s):
    key = s["id"] + str(now().date())
    await lock(d, key)

    def stamp(k):
        return f"{now().date()}T{s[k]}:00+05:30"

    return await find(d, "session", key) or await add(
        d,
        "session",
        dict(
            slot=s["id"],
            start=stamp("start"),
            end=stamp("end"),
            status="SCHEDULED",
            policy=await policy(d),
        ),
        key,
    )


async def authorize(d, id, u):
    await lock(d, id)
    session = await get(d, "session", id)
    s = await call("slot", "internal/slot/" + session.data["slot"])
    check(u["role"] in ("ADMIN", "SUPER_ADMIN") or u["id"] in s["trainers"])
    return session, s


def within(session, s):
    check(
        scheduled(s)
        and datetime.fromisoformat(session.data["start"]) - timedelta(minutes=15)
        <= now()
        < datetime.fromisoformat(session.data["end"]),
        "WRONG_SLOT_TIME",
    )


@app.get("/sessions")
async def sessions(u=roles("TRAINER", "ADMIN", "SUPER_ADMIN"), d=D):
    slots = await call("slot", "internal/export")
    ids = [s["id"] for s in slots if not s.get("deleted") and
           (u["role"] != "TRAINER" or u["id"] in s["trainers"])]
    return [
        e.view()
        for e in await rows(d, "session")
        if e.data["slot"] in ids and e.data["start"].startswith(str(now().date()))
    ]


@app.post("/sessions/{id}/open")
async def start(id: UUID, u=T, d=D):
    e, s = await authorize(d, id, u)
    within(e, s)
    check(e.data["status"] == "SCHEDULED")
    e.change(status="OPEN", trainer=u["id"])
    return e.view()


async def members(e):
    return await call("allocation", "internal/roster/" + e.data["slot"])


@app.get("/sessions/{id}/roster")
async def roster(id: UUID, u=roles("TRAINER", "ADMIN", "SUPER_ADMIN"), d=D):
    e, s = await authorize(d, id, u)
    return [r.view() for r in await rows(d, "record", parent=e.id)]


class Scan(BaseModel):
    token: str = ""
    registration: str = ""
    reason: str = ""


@app.post("/sessions/{id}/scan")
async def scan(id: UUID, x: Scan, u=T, d=D):
    e, s = await authorize(d, id, u)
    within(e, s)
    check(e.data["status"] == "OPEN", "Session closed")
    if x.token:
        m = await call(
            "allocation", "internal/verify", dict(token=x.token, slot=s["id"])
        )
        p = await call("student", "internal/profile/" + m["owner"])
    else:
        check(
            x.reason.strip() and x.registration, "Registration and reason required", 422
        )
        for m in await members(e):
            p = await call("student", "internal/profile/" + m["owner"])
            if p["registration"] == x.registration:
                break
        else:
            raise HTTPException(404, "INACTIVE_MEMBERSHIP")
        a = await call("identity", "internal/user/" + m["owner"])
        check(
            a["active"]
            and a["role"] == "STUDENT"
            and s["gender"] in ("any", p["gender"])
        )
    check(p["active"])
    late = (now() - datetime.fromisoformat(e.data["start"])).total_seconds() / 60
    policy = e.data["policy"]
    event = (
        "PRESENT"
        if late <= policy["cutoff"]
        else "GRACE"
        if late <= policy["grace"]
        else "LATE"
    )
    record = await post(
        d, e, m, event, "QR" if x.token else "MANUAL", u["id"], x.reason
    )
    return dict(
        record, name=p["name"], registration=p["registration"], photo=p.get("photo")
    )


async def finish(d, e, s):
    if e.data["status"] in ("FINAL", "CANCELLED"):
        return
    day = e.data["start"][:10]
    if e.data["status"] != "OPEN" or day in s["closures"] or not s["active"]:
        e.change(status="CANCELLED")
        for r in await rows(d, "record", parent=e.id):
            await post(
                d,
                e,
                dict(id=r.data["allocation"], owner=r.owner_id),
                "EXCUSED",
                "CORRECTION",
                "system",
                "Closure",
            )
        return
    check(now() >= datetime.fromisoformat(e.data["end"]), "Session has not ended", 409)
    e.change(status="FINAL")
    for m in await members(e):
        if m["since"] > e.data["start"] or await find(
            d, "record", e.id + ":" + m["id"]
        ):
            continue
        approved = await rows(d, "leave", owner=m["owner"], day=day, status="APPROVED")
        await post(
            d,
            e,
            m,
            "EXCUSED" if approved else "ABSENT",
            "SYSTEM",
            "system",
            "Session finalized",
        )


@app.post("/sessions/{id}/close")
async def close(id: UUID, u=T, d=D):
    e, s = await authorize(d, id, u)
    check(e.data["status"] == "OPEN")
    await finish(d, e, s)
    return e.view()


@app.post("/internal/tick", dependencies=[I])
async def tick(d=D):
    await lock(d, "tick")
    slots = {s["id"]: s for s in await call("slot", "internal/export")}
    for s in sorted(slots.values(), key=lambda s: s["id"]):
        if scheduled(s):
            await ensure(d, s)
    for e in await rows(d, "session"):
        if e.data["status"] in (
            "OPEN",
            "SCHEDULED",
        ) and now() >= datetime.fromisoformat(e.data["end"]):
            await lock(d, e.id)
            await d.refresh(e)
            await finish(d, e, slots[e.data["slot"]])


@app.get("/attendance")
async def history(u=U, d=D):
    check(u["role"] != "TRAINER")
    return {
        k: [
            r.view()
            for r in await rows(d, k, owner=u["id"] if u["role"] == "STUDENT" else None)
        ]
        for k in ("record", "ledger", "leave")
    }


@app.post("/attendance/{id}/correct")
async def correct(
    id: UUID,
    event: Literal["PRESENT", "LATE", "GRACE", "ABSENT", "EXCUSED"],
    reason: str,
    u=A,
    d=D,
):
    r = await get(d, "record", id)
    e, s = await authorize(d, r.parent, u)
    await d.refresh(r)
    check(reason.strip() and e.data["status"] == "FINAL")
    await actor(d, u["id"], reason)
    return await post(
        d,
        e,
        dict(id=r.data["allocation"], owner=r.owner_id),
        event,
        "CORRECTION",
        u["id"],
        reason,
    )


@app.post("/leave")
async def leave(day: date, reason: str, u=S, d=D):
    check(reason.strip())
    return (
        await add(
            d,
            "leave",
            dict(day=str(day), reason=reason, status="PENDING"),
            u["id"] + str(day),
            u["id"],
        )
    ).view()


@app.post("/leave/{id}")
async def approve(id: UUID, approve: bool, u=A, d=D):
    await lock(d, id)
    l = await get(d, "leave", id)
    check(l.data["status"] == "PENDING")
    l.change(status="APPROVED" if approve else "REJECTED")
    if approve:
        for r in await rows(d, "record", owner=l.owner_id, event="ABSENT"):
            if r.data["scheduled"][:10] == l.data["day"]:
                await correct(r.id, "EXCUSED", "Approved leave", u, d)
    return l.view()


@app.post("/internal/score/{id}", dependencies=[I])
async def score(id: UUID, x: dict, d=D):
    p = await policy(d)
    begin = datetime.fromisoformat(x["since"])
    end = begin + timedelta(days=p["days"])
    records = [
        r
        for r in await rows(d, "record", allocation=str(id))
        if begin <= datetime.fromisoformat(r.data["scheduled"]) < end
        and r.data["event"] != "EXCUSED"
        and (await get(d, "session", r.parent)).data["status"] == "FINAL"
    ]
    total = sum(r.data["points"] for r in records)
    n = len(records)
    return dict(
        due=now() >= end,
        low=n >= p["minimum"] and total < n * p["threshold"],
        points=total,
        count=n,
        appeal_days=p["appeal_days"],
        period_end=end.isoformat(),
    )


@app.get("/internal/export", dependencies=[I])
async def export(d=D):
    return [r.view() for r in await rows(d, "record")]
