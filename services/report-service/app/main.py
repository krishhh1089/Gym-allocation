from common.core import *
from fastapi.responses import Response
from collections import Counter
from openpyxl import Workbook
import io, csv

types = [
    "roster",
    "waiting",
    "revoked",
    "utilization",
    "attendance",
    "punctuality",
    "points",
    "low-score",
    "trainer",
    "peak",
    "complaints",
    "audit",
]


class Report(BaseModel):
    kind: str
    start: date | None = None
    end: date | None = None
    department: str = ""
    slot: UUID | None = None
    gym: UUID | None = None


@app.post("/reports")
async def request(x: Report, u=A, d=D):
    check(
        x.kind in types and (not x.start or not x.end or x.start <= x.end),
        "Invalid filters",
        422,
    )
    check(x.kind != "audit" or u["role"] == "SUPER_ADMIN")
    return (
        await add(
            d,
            "report",
            dict(x.model_dump(mode="json"), status="QUEUED", attempts=0),
            owner=u["id"],
        )
    ).view()


@app.get("/reports")
async def reports(u=A, d=D):
    return [
        {k: v for k, v in e.view().items() if k != "rows"}
        for e in await rows(d, "report", owner=u["id"])
    ]


async def generate(x):
    kind = x["kind"]

    def within(day):
        return (not x["start"] or day >= x["start"]) and (
            not x["end"] or day <= x["end"]
        )

    if kind == "audit":
        return [
            dict(row, service=s)
            for s in "identity student slot allocation attendance notification complaint report".split()
            for row in await call(s, "internal/audit")
            if within(row["at"][:10])
        ]
    if kind == "complaints":
        counts = Counter(
            (r["category"], r["status"])
            for r in await call("complaint", "internal/export")
            if within(r["created"][:10])
        )
        return [dict(category=k, status=s, count=n) for (k, s), n in counts.items()]
    students = {p["owner"]: p for p in await call("student", "internal/export")}
    slots = {
        s["id"]: s
        for s in await call("slot", "internal/export")
        if (not x["gym"] or x["gym"] == s["gym"])
        and (not x["slot"] or x["slot"] == s["id"])
    }
    source = (
        "allocation"
        if kind in ("roster", "waiting", "revoked", "utilization", "low-score")
        else "attendance"
    )
    data = []
    for r in await call(source, "internal/export"):
        p = students.get(r["owner"], {})
        if (
            r["slot"] not in slots
            or x["department"]
            and p.get("department") != x["department"]
        ):
            continue
        if not within(r.get("scheduled", r["created"])[:10]):
            continue
        if source == "allocation" and r["status"] not in {
            "waiting": ["WAITLISTED"],
            "revoked": ["REVOKED"],
            "low-score": ["UNDER_REVIEW"],
        }.get(kind, ["ACTIVE", "UNDER_REVIEW"]):
            continue
        data.append(
            dict(
                r,
                registration=p.get("registration"),
                department=p.get("department"),
                facility=slots[r["slot"]]["facility"],
            )
        )
    if kind == "utilization":
        count = Counter(r["slot"] for r in data)
        return [
            dict(
                slot=k,
                facility=s["facility"],
                capacity=s["capacity"],
                occupied=count[k],
                percent=100 * count[k] / s["capacity"],
            )
            for k, s in slots.items()
        ]
    if kind in ("trainer", "peak", "points"):
        totals = Counter()
        for r in data:
            if kind == "points":
                totals[r["registration"]] += r["points"]
            elif r["event"] not in ("ABSENT", "EXCUSED"):
                totals[
                    r["trainer"] if kind == "trainer" else r["scheduled"][11:16]
                ] += 1
        return [{kind: k, "total": n} for k, n in totals.most_common()]
    return data


@app.post("/internal/tick", dependencies=[I])
async def tick(d=D):
    job = await d.scalar(
        select(Entry)
        .where(text("kind='report' and data->>'status'='QUEUED'"))
        .order_by(Entry.seq)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job:
        try:
            job.change(rows=await generate(job.data), status="READY")
        except Exception as e:
            n = job.data["attempts"] + 1
            job.change(
                status="FAILED" if n >= 3 else "QUEUED",
                attempts=n,
                error=type(e).__name__,
            )


@app.get("/reports/{id}")
async def download(id: UUID, excel: bool = False, u=A, d=D):
    e = await get(d, "report", id)
    check(e.owner_id == u["id"] and e.data["status"] == "READY")
    check(e.data["kind"] != "audit" or u["role"] == "SUPER_ADMIN")
    data = e.data["rows"]
    keys = sorted({k for row in data for k in row})

    def safe(v):
        if isinstance(v, (int, float)):
            return v
        s = str(v)
        return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s

    lines = [keys] + [[safe(row.get(k, "")) for k in keys] for row in data]
    if excel:
        buf = io.BytesIO()
        book = Workbook()
        for line in lines:
            book.active.append(line)
        book.save(buf)
    else:
        buf = io.StringIO()
        csv.writer(buf).writerows(lines)
    ext = "xlsx" if excel else "csv"
    return Response(
        buf.getvalue(),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="gym-{id}.{ext}"'},
    )
