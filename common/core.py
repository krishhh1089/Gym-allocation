import os, secrets, httpx, json, asyncio, time
from datetime import datetime, timedelta, timezone, date
from uuid import UUID, uuid4
from fastapi import FastAPI, Request, HTTPException, Depends, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text, select, Column, String, BigInteger, DateTime
from sqlalchemy.dialects.postgresql import UUID as PGUUID, JSONB
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.exc import IntegrityError
from redis.asyncio import Redis
from common.peers import authenticate as identify_peer, credential

env = os.environ
service = env["SERVICE"]
origin = env["ORIGIN"]
ist = timezone(timedelta(hours=5, minutes=30))


def now():
    return datetime.now(ist)


def uid():
    return str(uuid4())


def check(condition, message="Forbidden", status=403):
    if not condition:
        raise HTTPException(status, message)


app = FastAPI()
cache = Redis(
    host="redis",
    password=env.get("CACHE_PASSWORD"),
    decode_responses=True,
    socket_timeout=3,
)
client = httpx.AsyncClient(timeout=12, transport=httpx.AsyncHTTPTransport(retries=1))
engine = create_async_engine(
    f"postgresql+asyncpg://{env.get('DB_USER', 'api_' + service)}:{env['PASSWORD']}@db/gym_{service}",
    pool_pre_ping=True,
    hide_parameters=True,
    pool_size=6,
    max_overflow=3,
)
Session = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Entry(Base):
    __tablename__ = "entries"
    id = Column(PGUUID(as_uuid=False), primary_key=True)
    kind = Column(String)
    key = Column(String)
    seq = Column(BigInteger)
    owner_id = Column(PGUUID(as_uuid=False))
    parent = Column(PGUUID(as_uuid=False))
    created = Column(DateTime(timezone=True))
    data = Column(JSONB)

    def view(self):
        return dict(
            self.data,
            id=str(self.id),
            owner=self.owner_id,
            parent=self.parent,
            seq=self.seq,
            created=self.created.isoformat(),
        )

    def change(self, **kw):
        self.data = {**self.data, **kw}


async def db():
    async with Session.begin() as session:
        yield session
        await session.flush()


D = Depends(db, scope="function")


async def lock(d, key):
    await d.execute(
        text("select pg_advisory_xact_lock(hashtextextended(:k,0))"), {"k": str(key)}
    )


async def rows(d, kind, owner=None, parent=None, **fields):
    q = select(Entry).where(text("kind=cast(:kind as category)")).order_by(Entry.seq)
    if owner:
        q = q.where(Entry.owner_id == owner)
    if parent:
        q = q.where(Entry.parent == parent)
    if fields:
        q = q.where(Entry.data.contains(fields))
    return (await d.scalars(q, {"kind": kind})).all()


async def find(d, kind, key):
    return await d.scalar(
        select(Entry).where(text("kind=cast(:k as category)"), Entry.key == str(key)),
        {"k": kind},
    )


async def get(d, kind, id):
    try:
        id = str(UUID(str(id)))
    except ValueError:
        raise HTTPException(422, "Invalid ID")
    e = await d.get(Entry, id)
    check(e and e.kind == kind, "Not found", 404)
    return e


async def add(d, kind, data, key=None, owner=None, parent=None):
    i = uid()
    await d.flush()
    await d.execute(
        text("""insert into entries(id,kind,key,owner_id,parent,data)
        values(cast(:id as uuid),cast(:kind as category),:key,cast(:owner as uuid),cast(:parent as uuid),cast(:data as jsonb))"""),
        dict(
            id=i,
            kind=kind,
            key=str(key or i),
            owner=owner,
            parent=parent,
            data=json.dumps(data, default=str),
        ),
    )
    return await get(d, kind, i)


async def notify(d, owner, message):
    await add(d, "outbox", dict(message=message, attempts=0), owner=owner)


async def call(name, path, body=None, token=None):
    headers = (
        {"x-service": credential(service)}
        if token is None
        else {"cookie": "access=" + token}
    )
    r = await client.request(
        "GET" if body is None else "POST",
        f"http://{name}:8000/" + path,
        headers=headers,
        json=body,
    )
    if r.is_error:
        raise HTTPException(r.status_code, r.json().get("detail", "Upstream failure"))
    return r.json()


async def actor(d, id, reason=""):
    await d.execute(
        text("select set_config('gym.actor',:a,true),set_config('gym.reason',:r,true)"),
        dict(a=id, r=reason),
    )


async def internal(r: Request, d=D):
    caller = identify_peer(r.headers.get("x-service", ""), service, r.url.path)
    check(caller)
    await actor(d, "service:" + caller)


I = Depends(internal)


def roles(*allowed):
    async def authenticate(r: Request, d=D):
        if r.method != "GET":
            check(r.headers.get("origin") == origin, "Origin denied")
        token = r.cookies.get("access", "")
        check(token, "Sign in required", 401)
        u = await call("identity", "auth/me", token=token)
        check(not allowed or u["role"] in allowed)
        bucket = f"user:{service}:{u['id']}:{int(time.time() / 60)}"
        async with cache.pipeline() as batch:
            count, _ = await batch.incr(bucket).expire(bucket, 65).execute()
        check(
            count <= (2000 if u["role"] in ("ADMIN", "SUPER_ADMIN") else 240),
            "Request limit exceeded",
            429,
        )
        await actor(d, u["id"], r.headers.get("x-reason", "")[:500])
        return u

    return Depends(authenticate)


A = roles("ADMIN", "SUPER_ADMIN")
S = roles("STUDENT")
T = roles("TRAINER")
U = roles()


@app.exception_handler(IntegrityError)
async def conflict(r, e):
    return JSONResponse({"detail": "Conflicting record"}, 409)


@app.get("/health")
async def health():
    return {"service": service}


@app.get("/ready")
async def ready(d=D):
    await cache.ping()
    await d.execute(text("select 1 from entries limit 1"))
    return await health()


@app.get("/internal/audit", dependencies=[I])
async def audit(d=D):
    return (
        (await d.execute(text("select * from audit order by id desc limit 5000")))
        .mappings()
        .all()
    )


@app.post("/internal/deliver", dependencies=[I])
async def deliver(d=D):
    jobs = await d.scalars(
        select(Entry)
        .where(text("kind='outbox' AND (data->>'attempts')::int<6"))
        .limit(30)
        .with_for_update(skip_locked=True)
    )
    for job in jobs:
        try:
            await call("notification", "internal/notice", job.view())
            await d.delete(job)
        except (httpx.HTTPError, HTTPException):
            job.change(attempts=job.data["attempts"] + 1)
