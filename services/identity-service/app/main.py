from common.core import *
import jwt, hashlib, base64, logging
from urllib.parse import urlencode
from fastapi.responses import RedirectResponse
from typing import Literal

callback = origin + "/api/auth/callback"
secure = origin.startswith("https:")
secret = env["JWT_SECRET"]


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def email_of(email):
    e = email.strip().lower()
    check(
        e.count("@") == 1
        and e.split("@")[0]
        and e.endswith("@" + env["DOMAIN"])
        and not any(c.isspace() for c in e),
        "University email required",
        422,
    )
    return e


@app.get("/auth/login")
async def login(d=D):
    check(
        env["GOOGLE_ID"] and env["GOOGLE_SECRET"], "Google login is not configured", 503
    )
    state = secrets.token_urlsafe()
    nonce = secrets.token_urlsafe()
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    await add(d, "state", {"nonce": nonce, "verifier": verifier}, digest(state))
    response = RedirectResponse(
        "https://accounts.google.com/o/oauth2/v2/auth?"
        + urlencode(
            dict(
                client_id=env["GOOGLE_ID"],
                redirect_uri=callback,
                response_type="code",
                code_challenge=challenge,
                code_challenge_method="S256",
                scope="openid email",
                prompt="select_account",
                state=state,
                nonce=nonce,
                hd=env["DOMAIN"],
            )
        )
    )
    response.set_cookie(
        "state", state, 600, secure=secure, httponly=True, samesite="lax"
    )
    return response


async def issue(d, u, trainer_mode=False):
    refresh = secrets.token_urlsafe(48)
    session = await add(d, "session", {"trainer_mode": trainer_mode}, digest(refresh), u.id)
    access = jwt.encode(
        dict(
            sub=u.id,
            sid=session.id,
            exp=now() + timedelta(minutes=15),
            iss="gymslot",
            aud="portal",
        ),
        secret,
        algorithm="HS256",
    )
    response = RedirectResponse(origin, 303)
    response.headers["Cache-Control"] = "no-store"
    for k, v, age in [("access", access, 900), ("refresh", refresh, 86400)]:
        response.set_cookie(k, v, age, secure=secure, httponly=True, samesite="lax")
    response.delete_cookie("state")
    return response


@app.get("/auth/callback")
async def oauth(r: Request, code: str, state: str, d=D):
    check(secrets.compare_digest(state, r.cookies.get("state", "")))
    await lock(d, digest(state))
    saved = await find(d, "state", digest(state))
    check(
        saved
        and saved.data.get("verifier")
        and saved.created > now() - timedelta(minutes=10)
    )
    await d.delete(saved)
    token = (
        (
            await client.post(
                "https://oauth2.googleapis.com/token",
                data=dict(
                    code=code,
                    code_verifier=saved.data["verifier"],
                    client_id=env["GOOGLE_ID"],
                    client_secret=env["GOOGLE_SECRET"],
                    grant_type="authorization_code",
                    redirect_uri=callback,
                ),
            )
        )
        .json()
        .get("id_token")
    )
    check(token)
    keys = (await client.get("https://www.googleapis.com/oauth2/v3/certs")).json()[
        "keys"
    ]
    try:
        key = next(
            k for k in keys if k["kid"] == jwt.get_unverified_header(token)["kid"]
        )
        claims = jwt.decode(
            token,
            jwt.PyJWK.from_dict(key).key,
            algorithms=["RS256"],
            audience=env["GOOGLE_ID"],
            issuer=["accounts.google.com", "https://accounts.google.com"],
            leeway=5,  # Allow small clock differences between Docker and Google.
            options={"require": ["exp", "sub", "email"]},
        )
    except (StopIteration, jwt.InvalidTokenError, KeyError) as exc:
        logging.getLogger(__name__).warning(
            "Google ID token verification failed: %s", type(exc).__name__
        )
        raise HTTPException(401, "Invalid Google identity") from None
    check(
        claims.get("nonce") == saved.data["nonce"]
        and claims.get("email_verified") is True
        and claims.get("hd") == env["DOMAIN"]
    )
    email = email_of(claims["email"])
    await lock(d, email)
    u = await find(d, "user", email)
    if not u:
        role = "STUDENT"
        if email == env["BOOTSTRAP_EMAIL"].lower() and not await rows(
            d, "user", role="SUPER_ADMIN"
        ):
            role = "SUPER_ADMIN"
        u = await add(
            d, "user", dict(email=email, role=role, active=True, subject=claims["sub"]), email
        )
    check(
        u
        and u.data["active"]
        and u.data.get("subject", claims["sub"]) == claims["sub"],
        "Account unavailable",
    )
    u.change(subject=claims["sub"])
    return await issue(d, u)


async def current_session(r, d):
    try:
        c = jwt.decode(
            r.cookies.get("access", ""),
            secret,
            algorithms=["HS256"],
            issuer="gymslot",
            audience="portal",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Please sign in")
    s = await d.get(Entry, c["sid"])
    check(s and s.kind == "session" and s.owner_id == c["sub"], "Session revoked", 401)
    a = await user(c["sub"], d=d)
    check(a["active"])
    return s, a


@app.get("/auth/me")
async def me(r: Request, d=D):
    s, a = await current_session(r, d)
    if a["dual_role"] and s.data.get("trainer_mode"):
        a["role"] = "TRAINER"
    return a


@app.post("/auth/role")
async def switch_role(r: Request, role: Literal["SUPER_ADMIN", "TRAINER"], d=D):
    check(r.headers.get("origin") == origin, "Origin denied")
    s, a = await current_session(r, d)
    check(a["dual_role"])
    await actor(d, a["id"], "Switch to " + role)
    s.change(trainer_mode=role == "TRAINER")
    return {"role": role}


@app.post("/auth/logout")
@app.post("/auth/refresh")
async def rotate(r: Request, d=D):
    check(r.headers.get("origin") == origin)
    key = digest(r.cookies.get("refresh", ""))
    await lock(d, key)
    s = await find(d, "session", key)
    res = JSONResponse({"signedOut": True})
    if s:
        account = await get(d, "user", s.owner_id)
        await lock(d, account.key)
        await d.refresh(account)
        if not await find(d, "session", key):
            raise HTTPException(401, "Session revoked")
        await d.delete(s)
    if r.url.path.endswith("refresh"):
        check(s and s.created > now() - timedelta(days=1), "Session expired", 401)
        u = await get(d, "user", s.owner_id)
        check(u.data["active"])
        res = await issue(d, u, s.data.get("trainer_mode", False))
        res.status_code = 200
        del res.headers["location"]
    else:
        for k in ["access", "refresh"]:
            res.delete_cookie(k)
    return res


def public(e):
    return dict(id=e.id, dual_role=e.data["role"] == "SUPER_ADMIN" and
                e.data.get("trainer_access") is True,
                **{k: e.data[k] for k in ["email", "active", "role"]})


@app.get("/internal/user/{id}", dependencies=[I])
async def user(id: str, d=D):
    return public(await get(d, "user", id))


@app.get("/users")
async def users(u=A, d=D):
    return [public(e) for e in await rows(d, "user")]


class Account(BaseModel):
    email: str
    role: Literal["ADMIN", "SUPER_ADMIN", "STUDENT", "TRAINER"] = "STUDENT"
    active: bool = True


@app.post("/internal/provision", dependencies=[I])
async def provision(x: Account, d=D):
    email = email_of(x.email)
    await lock(d, email)
    e = await find(d, "user", email)
    check(not e or e.data["role"] == "STUDENT", "Role conflict", 409)
    return public(
        e or await add(d, "user", dict(email=email, role="STUDENT", active=True), email)
    )


@app.post("/users")
async def save(x: Account, u=roles("SUPER_ADMIN"), d=D):
    email = email_of(x.email)
    check(email != u["email"])
    await lock(d, email)
    e = await find(d, "user", email)
    if not e:
        e = await add(d, "user", x.model_dump(), email)
    e.change(email=email, role=x.role, active=x.active)
    for s in await rows(d, "session", owner=e.id):
        await d.delete(s)
    return public(e)


@app.post("/internal/tick", dependencies=[I])
async def clean(d=D):
    await d.execute(
        text(
            "DELETE FROM entries WHERE (kind='state' AND created<now()-interval '10 minutes') OR (kind='session' AND created<now()-interval '1 day')"
        )
    )
