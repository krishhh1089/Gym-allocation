from common.core import *
from pydantic import AwareDatetime

live = ("ACTIVE", "UNDER_REVIEW")


class Window(BaseModel):
    slot: UUID
    opens: AwareDatetime
    closes: AwareDatetime
    expires: AwareDatetime
    eligible: list[UUID] = []
    seats: int = Field(gt=0)
    name: str = Field(default="", max_length=100)
    waitlist: bool = True
    department: str = Field(default="", max_length=160)
    year: int | None = Field(default=None, ge=1, le=10)
    gender: str = Field(default="", max_length=32)


class UpdateWindow(Window):
    id: UUID | None = None


class Publication(BaseModel):
    items: list[UpdateWindow] = Field(min_length=1, max_length=100)


class CloseWindows(BaseModel):
    ids: list[UUID] = Field(min_length=1, max_length=100)


async def slot(id):
    return await call("slot", f"internal/slot/{id}")


@app.post("/windows")
async def window(x: Window, u=A, d=D):
    return (await publish(Publication(items=[UpdateWindow(**x.model_dump())]), u, d))[0]


@app.post("/windows/batch")
async def publish(batch: Publication, u=A, d=D):
    ids = sorted(str(x.slot) for x in batch.items)
    check(len(ids) == len(set(ids)), "Duplicate slot", 422)
    for sid in ids:
        await lock(d, sid)
    return [await save_window(x, d) for x in batch.items]


async def save_window(x, d):
    s = await slot(x.slot)
    check(s["active"], "Gym or slot is inactive", 422)
    check(
        x.opens < x.closes < x.expires and x.seats <= s["capacity"],
        "Check registration dates and slot capacity",
        422,
    )
    data = x.model_dump(mode="json", exclude={"id"})
    current = None
    if x.id:
        current = await get(d, "window", x.id)
        check(current.data["slot"] == str(x.slot), "Slot cannot be changed", 422)
        members = await rows(d, "member", parent=str(x.id))
        if any(m.data["status"] in (*live, "WAITLISTED") for m in members):
            previous = Window(**current.data)
            check(x.expires >= previous.expires and x.seats >= previous.seats
                  and set(x.eligible) == set(previous.eligible)
                  and (x.department,x.year,x.gender)==(previous.department,previous.year,previous.gender),
                  "Existing bookings protect eligibility, seats and membership duration", 409)
    for w in await rows(d, "window", slot=str(x.slot)):
        if w.id == str(x.id) or w.data.get("closed"):
            continue
        check(
            x.opens >= datetime.fromisoformat(w.data["closes"])
            or x.closes <= datetime.fromisoformat(w.data["opens"]),
            f"Registration overlaps another window for {s['start']} – {s['end']}",
            409,
        )
    if current:
        current.change(**data, closed=False)
        return current.view()
    return (await add(d, "window", data)).view()


@app.post("/windows/close")
async def close_windows(batch: CloseWindows, u=A, d=D):
    entries = [await get(d, "window", i) for i in set(batch.ids)]
    for sid in sorted({w.data["slot"] for w in entries}):
        await lock(d, sid)
    for w in entries:
        await d.refresh(w)
        w.change(closed=True)
    return {"closed":len(entries)}


def matches(profile, data):
    return all(not data.get(k) or str(profile.get(k,"")).strip().casefold()
               == str(data[k]).strip().casefold() for k in ("department","year","gender"))


def opened(w):
    return (
        not w.data.get("closed") and datetime.fromisoformat(w.data["opens"])
        <= now()
        < datetime.fromisoformat(w.data["closes"])
    )


@app.post("/internal/deletion-check", dependencies=[I])
async def deletion_check(slots: list[UUID], d=D):
    ids = {str(i) for i in slots}
    for sid in sorted(ids):
        await lock(d, sid)
    members = any(m.data["slot"] in ids and m.data["status"] in (*live, "WAITLISTED")
                  for m in await rows(d, "member"))
    registrations = any(w.data["slot"] in ids and not w.data.get("closed")
                        and datetime.fromisoformat(w.data["closes"]) > now()
                        for w in await rows(d, "window"))
    return {"members": members, "registrations": registrations}


@app.get("/windows")
async def windows(u=U, d=D):
    items = []
    profile = None
    for w in await rows(d, "window"):
        v = w.view()
        if u["role"] == "STUDENT":
            if not opened(w) or v["eligible"] and u["id"] not in v["eligible"]:
                continue
            if any(v.get(k) for k in ("department","year","gender")):
                if profile is None:
                    profile = await call("student", "internal/profile/" + u["id"])
                if not matches(profile,v):
                    continue
        if u["role"] not in ("ADMIN","SUPER_ADMIN"):
            v.pop("eligible",None)
        items.append(v)
    return items


async def eligible(user, s, w, authenticated=None):
    if not s["active"] or w.data["eligible"] and user not in w.data["eligible"]:
        return False
    try:
        a = authenticated or await call("identity", "internal/user/" + user)
        if not a["active"] or a["role"] != "STUDENT":
            return False
        p = await call("student", "internal/profile/" + user)
        return p["active"] and matches(p,w.data) and s["gender"] in ("any", p["gender"])
    except HTTPException as e:
        if e.status_code != 404:
            raise
        return False


async def promote(d, s):
    members = await rows(d, "member", slot=s["id"])
    occupied = sum(m.data["status"] in live for m in members)
    for m in members:
        if m.data["status"] != "WAITLISTED":
            continue
        w = await get(d, "window", m.parent)
        if now() >= datetime.fromisoformat(w.data["expires"]):
            m.change(status="EXPIRED")
        elif not s["active"] or occupied >= s["capacity"]:
            break
        elif not await eligible(m.owner_id, s, w):
            m.change(status="CANCELLED")
        elif occupied >= w.data["seats"]:
            break
        else:
            m.change(status="ACTIVE", since=now().isoformat())
            occupied += 1
        await notify(d, m.owner_id, s["facility"] + " membership: " + m.data["status"])


@app.post("/allocations")
async def book(window: UUID, key: UUID = Header(alias="Idempotency-Key"), u=S, d=D):
    user = u["id"]
    await lock(d, user)
    k = user + ":" + str(key)
    previous = await find(d, "member", k)
    if previous:
        check(previous.parent == str(window), "Key reused", 409)
        return previous.view()
    w = await get(d, "window", window)
    sid = w.data["slot"]
    s = await slot(sid)
    # The student dependency has just validated this session with Identity.
    # Promotion and redemption still look up the member independently.
    original = w.data
    check(await eligible(user, s, w, authenticated=u), "Not eligible")
    await lock(d, sid)
    await d.refresh(w)
    check(opened(w), "Registration closed")
    if w.data != original:
        check(await eligible(user, s, w, authenticated=u), "Not eligible")
    active = await vacancy(d, sid, min(s["capacity"], w.data["seats"]))
    check(active or w.data.get("waitlist", True), "Slot full. Waiting list disabled.", 409)
    m = await add(
        d,
        "member",
        dict(
            slot=sid,
            status="ACTIVE" if active else "WAITLISTED",
            since=now().isoformat() if active else None,
        ),
        k,
        user,
        w.id,
    )
    await notify(d, user, s["facility"] + " membership: " + m.data["status"])
    return m.view()


async def vacancy(d, sid, limit):
    occupied, queued = (
        await d.execute(
            text("""
        SELECT count(*) FILTER (WHERE data->>'status' IN ('ACTIVE','UNDER_REVIEW')),
               count(*) FILTER (WHERE data->>'status'='WAITLISTED')
          FROM entries WHERE kind='member' AND data->>'slot'=:slot
    """),
            {"slot": sid},
        )
    ).one()
    return occupied < limit and not queued


@app.post("/allocations/{id}/transfer")
async def transfer(id: UUID, window: UUID, u=S, d=D):
    await lock(d, u["id"])
    m = await get(d, "member", id)
    w = await get(d, "window", window)
    dest = w.data["slot"]
    check(m.owner_id == u["id"] and m.data["slot"] != dest)
    for sid in sorted([m.data["slot"], dest]):
        await lock(d, sid)
    await d.refresh(m)
    await d.refresh(w)
    if m.data.get("replacement"):
        replacement = await get(d, "member", m.data["replacement"])
        check(replacement.parent == str(window))
        return replacement.view()
    check(m.data["status"] == "ACTIVE")
    s = await slot(dest)
    check(await eligible(m.owner_id, s, w) and opened(w))
    check(
        await vacancy(d, dest, min(s["capacity"], w.data["seats"])),
        "No unclaimed seat available",
        409,
    )
    await release(d, m, "CANCELLED")
    new = await add(
        d,
        "member",
        dict(slot=dest, since=now().isoformat(), status="ACTIVE", previous=m.id),
        owner=m.owner_id,
        parent=w.id,
    )
    m.change(replacement=new.id)
    await notify(d, m.owner_id, "Transferred to " + s["facility"])
    return new.view()


@app.get("/allocations")
async def memberships(u=U, d=D):
    check(u["role"] != "TRAINER")
    result = []
    for m in await rows(d, "member", owner=u["id"] if u["role"] == "STUDENT" else None):
        v = m.view()
        if v["status"] == "WAITLISTED":
            v["position"] = 1 + sum(
                e.seq < m.seq
                for e in await rows(d, "member", slot=v["slot"], status="WAITLISTED")
            )
        result.append(v)
    return result


async def locked(d, id):
    m = await get(d, "member", id)
    await lock(d, m.data["slot"])
    await d.refresh(m)
    return m


async def release(d, m, status):
    m.change(status=status, ended=now().isoformat())
    await notify(d, m.owner_id, "Membership " + status)
    await promote(d, await slot(m.data["slot"]))


@app.post("/allocations/{id}/cancel")
async def cancel(id: UUID, u=S, d=D):
    m = await locked(d, id)
    check(m.owner_id == u["id"])
    if m.data["status"] in (*live, "WAITLISTED"):
        await release(d, m, "CANCELLED")
    return m.view()


@app.post("/allocations/{id}/pass")
async def issue(id: UUID, u=S, d=D):
    m = await get(d, "member", id)
    check(m.owner_id == u["id"] and m.data["status"] in live)
    token = secrets.token_urlsafe(32)
    await cache.set("pass:" + token, m.id, ex=60)
    return dict(token=token)


@app.post("/internal/verify", dependencies=[I])
async def verify(x: dict, d=D):
    id = await cache.getdel("pass:" + x["token"])
    check(id, "EXPIRED_OR_INVALID_PASS")
    m = await get(d, "member", id)
    check(m.data["slot"] == x["slot"], "WRONG_FACILITY")
    check(
        m.data["status"] in live
        and await eligible(
            m.owner_id, await slot(x["slot"]), await get(d, "window", m.parent)
        ),
        "INACTIVE_MEMBERSHIP",
    )
    return m.view()


@app.get("/internal/roster/{sid}", dependencies=[I])
async def roster(sid: UUID, d=D):
    return [
        m.view()
        for m in await rows(d, "member", slot=str(sid))
        if m.data["status"] in live
    ]


@app.get("/internal/export", dependencies=[I])
async def export(d=D):
    return [m.view() for m in await rows(d, "member")]


@app.get("/reviews")
async def reviews(u=U, d=D):
    check(u["role"] != "TRAINER")
    return [
        r.view()
        for r in await rows(
            d, "review", owner=u["id"] if u["role"] == "STUDENT" else None
        )
    ]


@app.post("/reviews/{id}/appeal")
async def appeal(id: UUID, reason: str, u=S, d=D):
    await lock(d, id)
    r = await get(d, "review", id)
    check(
        reason.strip()
        and r.owner_id == u["id"]
        and r.data["status"] == "OPEN"
        and now() < datetime.fromisoformat(r.data["deadline"])
    )
    r.change(status="APPEALED", appeal=reason)
    return r.view()


async def score(m):
    return await call(
        "attendance",
        "internal/score/" + m.id,
        {"since": m.data.get("evaluated", m.data["since"])},
    )


@app.post("/reviews/{id}/decision")
async def decide(id: UUID, retain: bool, reason: str, u=A, d=D):
    await lock(d, id)
    r = await get(d, "review", id)
    m = await locked(d, r.parent)
    check(
        reason.strip()
        and r.data["status"] in ("OPEN", "APPEALED")
        and m.data["status"] == "UNDER_REVIEW"
    )
    if retain:
        m.change(status="ACTIVE", evaluated=r.data["period_end"])
    else:
        check(
            now() >= datetime.fromisoformat(r.data["deadline"])
            and (await score(m))["low"],
            "Appeal period open or score recovered",
            409,
        )
        await release(d, m, "REVOKED")
    r.change(status="RETAINED" if retain else "REVOKED", reason=reason)
    await notify(d, m.owner_id, "Decision: " + r.data["status"])
    return r.view()


@app.post("/internal/tick", dependencies=[I])
@app.post("/reviews/evaluate", dependencies=[A])
async def evaluate(d=D):
    await lock(d, "evaluation")
    for review in await rows(d, "review", status="OPEN"):
        remaining = datetime.fromisoformat(review.data["deadline"]) - now()
        if timedelta(0) < remaining <= timedelta(days=1) and not review.data.get(
            "reminded"
        ):
            await notify(
                d,
                review.owner_id,
                "Membership appeal due by " + review.data["deadline"],
            )
            review.change(reminded=True)
    for sid in sorted(
        {m.data["slot"] for m in await rows(d, "member", status="WAITLISTED")}
    ):
        await lock(d, sid)
        await promote(d, await slot(sid))
    for m in await rows(d, "member", status="ACTIVE"):
        result = await score(m)
        if not result["due"]:
            continue
        m = await locked(d, m.id)
        if m.data["status"] != "ACTIVE":
            continue
        if result["low"]:
            m.change(status="UNDER_REVIEW")
            deadline = now() + timedelta(days=result["appeal_days"])
            await add(
                d,
                "review",
                dict(result, status="OPEN", deadline=deadline.isoformat()),
                owner=m.owner_id,
                parent=m.id,
            )
            await notify(
                d, m.owner_id, "Low attendance. Appeal by " + deadline.isoformat()
            )
        else:
            m.change(evaluated=result["period_end"])
    return {"evaluated": True}
