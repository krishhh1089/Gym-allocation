from common.core import *
from typing import Literal


class Ticket(BaseModel):
    category: str = Field(min_length=2, max_length=80)
    priority: Literal["LOW", "NORMAL", "HIGH"] = "NORMAL"
    description: str = Field(min_length=5, max_length=4000)


@app.post("/complaints")
async def submit(x: Ticket, u=roles("STUDENT", "TRAINER"), d=D):
    return (
        await add(d, "ticket", dict(x.model_dump(), status="SUBMITTED"), owner=u["id"])
    ).view()


async def access(d, id, u):
    t = await get(d, "ticket", id)
    check(t.owner_id == u["id"] or u["role"] in ("ADMIN", "SUPER_ADMIN"))
    return t


@app.get("/complaints")
async def tickets(u=U, d=D):
    owner = None if u["role"] in ("ADMIN", "SUPER_ADMIN") else u["id"]
    return [
        dict(
            t.view(), comments=[c.view() for c in await rows(d, "comment", parent=t.id)]
        )
        for t in await rows(d, "ticket", owner=owner)
    ]


class Comment(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@app.post("/complaints/{id}/comments")
async def comment(id: UUID, x: Comment, u=U, d=D):
    t = await access(d, id, u)
    return (await add(d, "comment", x.model_dump(), owner=u["id"], parent=t.id)).view()


@app.patch("/complaints/{id}")
async def update(
    id: UUID, status: str, reason: str, staff: UUID | None = None, u=A, d=D
):
    await lock(d, id)
    t = await access(d, id, u)
    states = ["SUBMITTED", "UNDER_REVIEW", "IN_PROGRESS", "RESOLVED", "CLOSED"]
    old = t.data["status"]
    check(
        reason.strip()
        and old in states[:-1]
        and status in (states[states.index(old) + 1], "REJECTED"),
        "Invalid transition",
        409,
    )
    if staff:
        account = await call("identity", f"internal/user/{staff}")
        check(account["role"] in ("ADMIN", "SUPER_ADMIN") and account["active"])
        t.change(staff=str(staff))
    t.change(status=status)
    await add(
        d, "comment", dict(message=reason, status=status), owner=u["id"], parent=t.id
    )
    await notify(d, t.owner_id, "Complaint " + status)
    return t.view()


@app.post("/complaints/{id}/feedback")
async def rate(id: UUID, rating: int, u=U, d=D):
    t = await access(d, id, u)
    check(
        t.owner_id == u["id"]
        and t.data["status"] in ("RESOLVED", "CLOSED")
        and 1 <= rating <= 5
    )
    t.change(rating=rating)
    return t.view()


@app.get("/internal/export", dependencies=[I])
async def export(d=D):
    return [
        dict(category=t.data["category"], status=t.data["status"], created=t.created)
        for t in await rows(d, "ticket")
    ]
