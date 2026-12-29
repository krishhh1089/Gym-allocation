from common.core import *
import csv, io, base64
from openpyxl import load_workbook
from pydantic import ValidationError, ConfigDict
from sqlalchemy import func, or_
from typing import Literal


class StudentDetails(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True, str_min_length=1, str_max_length=160, extra="forbid"
    )
    registration: str
    name: str
    department: str
    programme: str
    year: int = Field(ge=1, le=10)
    semester: int = Field(ge=1, le=20)
    gender: str = "unspecified"


class Profile(StudentDetails):
    model_config = ConfigDict(extra="ignore")
    email: str
    active: bool = True


async def profile(d, user):
    records = await rows(d, "student", owner=user)
    check(records, "Profile missing", 404)
    return records[0]


@app.post("/students")
async def create(x: Profile, u=A, d=D):
    a = await call("identity", "internal/provision", {"email": x.email})
    await lock(d, a["id"])
    check(not await rows(d, "student", owner=a["id"]), "Profile already exists", 409)
    return (
        await add(
            d,
            "student",
            {**x.model_dump(), "email": a["email"]},
            x.registration,
            a["id"],
        )
    ).view()


@app.get("/students")
async def search(
    q: str = "", department: str = "", offset: int = 0, limit: int = 50, u=A, d=D
):
    check(0 < limit <= 500 and offset >= 0)
    return [
        e.view()
        for e in await rows(d, "student")
        if (not department or department == e.data["department"])
        and q.lower() in str(e.data).lower()
    ][offset : offset + limit]


@app.get("/students/me")
async def mine(u=S, d=D):
    return (await profile(d, u["id"])).view()


@app.get("/students/directory")
async def directory(
    q: str = "", department: str = "", programme: str = "",
    year: int | None = None, active: bool | None = None,
    sort: Literal["name", "registration", "recent", "year"] = "name",
    offset: int = 0, limit: int = 25, u=A, d=D,
):
    check(0 <= offset and 1 <= limit <= 100 and len(q) <= 160, "Invalid search", 422)
    base = Entry.kind == text("'student'")
    filters = [base]
    for key, value in (("department", department), ("programme", programme),
                       ("year", year), ("active", active)):
        if value is not None and value != "":
            filters.append(Entry.data.contains({key: value}))
    for term in q.strip().split()[:10]:
        filters.append(or_(*(Entry.data[k].astext.icontains(term, autoescape=True)
                             for k in ("name", "registration", "email"))))
    order = {"recent": Entry.seq.desc(), "year": Entry.data["year"].as_integer(),
             "name": func.lower(Entry.data["name"].astext),
             "registration": func.lower(Entry.data["registration"].astext)}[sort]
    total = await d.scalar(select(func.count()).select_from(Entry).where(*filters))
    page = await d.scalars(select(Entry).where(*filters).order_by(order, Entry.seq)
                           .offset(offset).limit(limit))
    return {"total": total, "items": [e.view() for e in page]}


@app.get("/students/filters")
async def directory_filters(u=A, d=D):
    result = {}
    for key in ("department", "programme", "year"):
        column = Entry.data[key].astext
        result[key] = list(await d.scalars(select(column).where(
            text("kind='student'"), column.is_not(None)).distinct().order_by(column)))
    return result


@app.post("/students/me")
async def register(x: StudentDetails, u=S, d=D):
    await lock(d, u["id"])
    check(not await rows(d, "student", owner=u["id"]), "Profile already exists", 409)
    registration = x.registration.upper()
    check(not await find(d, "student", registration), "Registration number already in use", 409)
    data = Profile(**x.model_dump(), email=u["email"])
    data.registration = registration
    return (await add(d, "student", data.model_dump(), registration, u["id"])).view()


@app.patch("/students/me")
async def contact(phone: str, u=S, d=D):
    check(6 <= len(phone) <= 16 and phone.lstrip("+").isdigit(), "Invalid phone", 422)
    (await profile(d, u["id"])).change(phone=phone)
    return {"saved": True}


@app.patch("/students/{id}")
async def update(id: UUID, x: Profile, u=A, d=D):
    p = await get(d, "student", id)
    check(x.email == p.data["email"])
    p.key = x.registration
    p.change(**x.model_dump())
    return p.view()


@app.post("/students/photo")
async def photo(url: str, u=S, d=D):
    from urllib.parse import urlsplit

    try:
        parsed = urlsplit(url)
        hosts = {
            h.strip().lower()
            for h in env.get("PHOTO_HOSTS", "srmap.edu.in").split(",")
            if h.strip()
        }
        check(
            parsed.scheme == "https"
            and parsed.hostname in hosts
            and parsed.port in (None, 443)
            and not parsed.username
            and not parsed.password
            and "\\" not in url
            and len(url) < 500
            and not any(ord(c) < 33 for c in url),
            "Use an approved university photo host",
            422,
        )
    except ValueError:
        raise HTTPException(422, "Invalid photo URL")
    return (
        await add(d, "photo", dict(url=url, status="PENDING"), owner=u["id"])
    ).view()


@app.get("/students/photos")
async def pending(u=A, d=D):
    return [p.view() for p in await rows(d, "photo", status="PENDING")]


@app.post("/students/photo/{id}")
async def approve(id: UUID, approve: bool, u=A, d=D):
    await lock(d, id)
    p = await get(d, "photo", id)
    check(p.data["status"] == "PENDING")
    if approve:
        (await profile(d, p.owner_id)).change(photo=p.data["url"])
    p.change(status="APPROVED" if approve else "REJECTED")
    return p.view()


@app.get("/internal/profile/{id}", dependencies=[I])
async def lookup(id: UUID, d=D):
    return (await profile(d, str(id))).view()


@app.get("/internal/export", dependencies=[I])
async def export(d=D):
    return [p.view() for p in await rows(d, "student")]


class Batch(BaseModel):
    content: str = Field(min_length=1, max_length=2400000)
    excel: bool = False
    commit: bool = False


def parse_sheet(x):
    try:
        if x.excel:
            import zipfile

            file = io.BytesIO(base64.b64decode(x.content, validate=True))
            with zipfile.ZipFile(file) as archive:
                files = archive.infolist()
                check(len(files) <= 150 and sum(f.file_size for f in files) < 5000000)
                check(
                    not any(
                        f.filename.lower().endswith((".bin", ".vba"))
                        or "externallinks" in f.filename.lower()
                        for f in files
                    )
                )
            book = load_workbook(file, read_only=True, data_only=True, keep_links=False)
            sheet = book.active
            check((sheet.max_column or 0) <= 20 and (sheet.max_row or 0) <= 501)
            it = sheet.iter_rows(max_col=20, values_only=True)
            header = next(it)
            check(len(set(h for h in header if h)) == sum(bool(h) for h in header))
            it = ({k: v for k, v in zip(header, r) if k} for r in it)
        else:
            it = csv.DictReader(io.StringIO(x.content.lstrip("\ufeff")))
        from itertools import islice

        batch = list(islice(it, 501))
        if x.excel:
            book.close()
    except Exception:
        raise HTTPException(422, "Invalid file")
    check(0 < len(batch) <= 500, "Use 1–500 rows", 422)
    return batch


@app.post("/students/eligibility")
async def eligibility(x: Batch, u=A, d=D):
    batch = parse_sheet(x)
    profiles = await rows(d, "student")
    result = set()
    for i, row in enumerate(batch, 2):
        values = {k: str(row[k]).strip().casefold() for k in ("registration","email")
                  if row.get(k) and str(row[k]).strip()}
        matches = [p for p in profiles if values and p.data["active"] and
                   all(str(p.data[k]).strip().casefold() == v for k,v in values.items())]
        check(len(matches)==1, f"Row {i}: provide a matching active student email or registration", 422)
        result.add(matches[0].owner_id)
    return sorted(result)


@app.post("/students/import")
async def upload(x: Batch, u=A, d=D):
    batch = parse_sheet(x)
    existing = await rows(d, "student")
    regs = {p.key for p in existing}
    emails = {p.data["email"] for p in existing}
    errors = {}
    valid = []
    for n, row in enumerate(batch, 2):
        try:
            p = Profile(**row)
            p.email = p.email.lower()
            if (
                p.email in emails
                or p.registration in regs
                or p.email.count("@") != 1
                or not p.email.endswith("@" + env["DOMAIN"])
                or not p.email.split("@")[0]
                or any(c.isspace() for c in p.email)
            ):
                raise ValueError()
            regs.add(p.registration)
            emails.add(p.email)
            valid.append(p)
        except (ValidationError, ValueError, TypeError):
            errors[n] = "Duplicate or invalid profile"
    if x.commit and not errors:
        for p in valid:
            await create(p, u, d)
    return dict(
        errors=errors,
        valid=len(valid),
        imported=len(valid) if x.commit and not errors else 0,
    )
