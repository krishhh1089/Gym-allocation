from common.core import *
from typing import Annotated

Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class Gym(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    location: str
    opens: Clock
    closes: Clock
    days: list[int] = [0, 1, 2, 3, 4, 5]
    closures: list[date] = []
    active: bool = True
    trainers: list[UUID] = []


class Slot(BaseModel):
    gym: UUID
    start: Clock
    end: Clock
    days: list[int]
    capacity: int = Field(gt=0, le=5000)
    trainers: list[UUID] = []
    gender: str = "any"
    active: bool = True


@app.get("/gyms")
async def gyms(d=D):
    return [{k:v for k,v in g.view().items() if k != "trainers"} for g in await rows(d, "gym") if not g.data.get("deleted")]


@app.get("/gyms/manage")
async def managed_gyms(u=A, d=D):
    return [g.view() for g in await rows(d, "gym") if not g.data.get("deleted")]


async def remove_slots(d, items):
    if not items:
        return
    result = await call("allocation", "internal/deletion-check", [s.id for s in items])
    check(not result["members"], "Active memberships or waiting students remain. Resolve them before deleting.", 409)
    check(not result["registrations"], "Close open and scheduled registrations in Booking registration before deleting.", 409)
    for item in items:
        item.change(active=False, deleted=True)


@app.delete("/gyms/{id}")
async def delete_gym(id: UUID, u=A, d=D):
    await lock(d, id)
    g = await get(d, "gym", id)
    check(not g.data.get("deleted"), "Gym already deleted", 404)
    children = [s for s in await rows(d, "slot", parent=g.id) if not s.data.get("deleted")]
    await remove_slots(d, children)
    g.change(active=False, deleted=True)
    return {"deleted": True, "slots": len(children)}


@app.delete("/slots/{id}")
async def delete_slot(id: UUID, u=A, d=D):
    s = await get(d, "slot", id)
    await lock(d, s.parent)
    await d.refresh(s)
    check(not s.data.get("deleted"), "Slot already deleted", 404)
    await remove_slots(d, [s])
    return {"deleted": True}


async def validate_trainers(ids):
    for tid in set(ids):
        trainer = await call("identity", f"internal/user/{tid}")
        check(trainer["active"] and (trainer["role"] == "TRAINER" or trainer.get("dual_role")),
              "Select an active trainer account", 422)


@app.post("/gyms")
@app.put("/gyms/{id}")
async def gym(x: Gym, id: UUID | None = None, u=A, d=D):
    check(
        x.opens < x.closes and set(x.days) <= set(range(7)) and x.days,
        "Invalid hours",
        422,
    )
    data = x.model_dump(mode="json")
    await validate_trainers(x.trainers)
    data["trainers"] = list(dict.fromkeys(data["trainers"]))
    if not id:
        return (await add(d, "gym", data)).view()
    await lock(d, id)
    g = await get(d, "gym", id)
    check(not g.data.get("deleted"), "Gym deleted", 404)
    previous = g.data.get("trainers", [])
    if "trainers" not in x.model_fields_set:
        data["trainers"] = previous
    for s in await rows(d, "slot", parent=str(id)):
        if s.data.get("deleted"):
            continue
        validate(data, s.data)
        extras = [t for t in s.data["trainers"] if t not in previous]
        assigned = list(dict.fromkeys(data["trainers"] + extras))
        if assigned != s.data["trainers"]:
            s.change(trainers=assigned)
    if set(data["closures"]) - set(g.data["closures"]):
        await notify(d, None, x.name + " closures: " + ", ".join(data["closures"]))
    g.change(**data)
    return g.view()


def validate(g, x):
    check(
        g["opens"] <= x["start"] < x["end"] <= g["closes"]
        and x["days"]
        and set(x["days"]) <= set(g["days"]),
        "Outside gym hours",
        422,
    )


@app.post("/slots")
@app.put("/slots/{id}")
async def slot(x: Slot, id: UUID | None = None, u=A, d=D):
    await lock(d, x.gym)
    g = await get(d, "gym", x.gym)
    check(not g.data.get("deleted"), "Gym deleted", 404)
    data = x.model_dump(mode="json")
    validate(g.data, data)
    data["trainers"] = list(dict.fromkeys(g.data.get("trainers", []) + data["trainers"]))
    await validate_trainers(data["trainers"])
    for s in await rows(d, "slot", parent=g.id, active=True):
        if s.id != str(id) and x.active and set(x.days) & set(s.data["days"]):
            check(
                x.end <= s.data["start"] or x.start >= s.data["end"],
                "Overlapping schedule",
                409,
            )
    if not id:
        return (await add(d, "slot", data, parent=g.id)).view()
    s = await get(d, "slot", id)
    check(not s.data.get("deleted"), "Slot deleted", 404)
    check(
        s.parent == g.id and x.capacity >= s.data["capacity"],
        "Facility changes and capacity reductions require a new slot",
        409,
    )
    s.change(**data)
    return s.view()


async def detail(d, s):
    g = await get(d, "gym", s.parent)
    return dict(
        s.view(),
        facility=g.data["name"],
        closures=g.data["closures"],
        active=g.data["active"] and s.data["active"],
    )


@app.get("/internal/slot/{id}", dependencies=[I])
async def one(id: UUID, d=D):
    return await detail(d, await get(d, "slot", id))


@app.get("/internal/export", dependencies=[I])
async def export(d=D):
    return [await detail(d, s) for s in await rows(d, "slot")]


@app.get("/slots")
async def browse(u=U, d=D):
    items = [s for s in await export(d) if not s.get("deleted")]
    if u["role"] == "TRAINER":
        return [s for s in items if u["id"] in s["trainers"]]
    if u["role"] == "STUDENT":
        for s in items:
            s.pop("trainers")
    return items
