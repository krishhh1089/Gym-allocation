"""Isolated local OIDC provider fixture. No Google credentials or external access."""

from app import main as identity_app
from common.core import *
from cryptography.hazmat.primitives.asymmetric import rsa
from urllib.parse import parse_qs, urlsplit
import jwt, base64, hashlib

assert env["TEST_RUN"] == "isolated"
identity = "oidc-" + uid() + "@srmap.edu.in"
env.update(
    GOOGLE_ID="qa.apps.googleusercontent.com",
    GOOGLE_SECRET=secrets.token_hex(),
    BOOTSTRAP_EMAIL="",
)
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
jwk.update(kid="qa", alg="RS256")
claims = {}
challenge = None


def provider(request):
    if request.url.path == "/token":
        p = parse_qs(request.content.decode())
        proof = hashlib.sha256(p["code_verifier"][0].encode()).digest()
        assert base64.urlsafe_b64encode(proof).decode().rstrip("=") == challenge
        return httpx.Response(
            200,
            json={
                "id_token": jwt.encode(
                    claims, key, headers={"kid": "qa"}, algorithm="RS256"
                )
            },
        )
    assert request.url.path == "/oauth2/v3/certs"
    return httpx.Response(200, json={"keys": [jwk]})


async def test():
    global challenge
    async with Session.begin() as db:
        u = await add(
            db, "user", dict(email=identity, role="STUDENT", active=True), identity
        )
    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(provider)) as upstream,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=identity_app.app),
            base_url=origin,
            headers={"Origin": origin},
        ) as browser,
    ):
        identity_app.client = upstream

        async def attempt(**changes):
            global challenge
            login = await browser.get("/auth/login")
            params = parse_qs(urlsplit(login.headers["location"]).query)
            challenge = params["code_challenge"][0]
            claims.update(
                sub="qa-subject",
                iss="https://accounts.google.com",
                aud=env["GOOGLE_ID"],
                nonce=params["nonce"][0],
                email=identity,
                email_verified=True,
                hd="srmap.edu.in",
                exp=int(time.time()) + 60,
            )
            claims.update(changes)
            return await browser.get(
                "/auth/callback", params=dict(code="test", state=params["state"][0])
            )

        for invalid in (
            dict(email_verified=False),
            dict(hd="outside.example"),
            dict(nonce="bad"),
            dict(aud="bad"),
            dict(iss="bad"),
            dict(exp=1),
            dict(email="unknown-" + identity),
        ):
            assert (await attempt(**invalid)).status_code in (401, 403)
        response = await attempt()
        assert response.status_code == 303
        assert (await browser.get("/auth/me")).json()["id"] == u.id
        before = browser.cookies["access"]
        old = browser.cookies["refresh"]
        assert (await browser.post("/auth/refresh")).status_code == 200
        assert before != browser.cookies["access"] and old != browser.cookies["refresh"]
        assert (
            await browser.post("/auth/refresh", headers={"cookie": "refresh=" + old})
        ).status_code == 401
        assert (
            await browser.post(
                "/auth/logout", headers={"origin": "https://outside.example"}
            )
        ).status_code == 403
        async with Session.begin() as d:
            (await get(d, "user", u.id)).change(active=False)
        assert (await browser.get("/auth/me")).status_code == 403
        assert (await browser.post("/auth/refresh")).status_code == 403
        assert (await browser.post("/auth/logout")).status_code == 200
        assert (await browser.get("/auth/me")).status_code == 401
        assert (
            await client.get(
                "http://identity:8000/internal/audit",
                headers={"x-service": "identity." + env["PEER_TOKEN"]},
            )
        ).status_code == 403
        print(
            "PASS: isolated signed OIDC, PKCE, 7 invalid flows, refresh, replay, CSRF, suspension, logout and service scope"
        )


asyncio.run(test())
