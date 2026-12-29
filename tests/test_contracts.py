import os, runpy, pytest, secrets

os.environ["JWT_SECRET"] = secrets.token_hex(32)
from pathlib import Path
from pydantic import ValidationError

os.environ.update(
    SERVICE="slot", PASSWORD="unused", ORIGIN="http://localhost", INTERNAL="test-only"
)
root = Path(__file__).resolve().parents[1]


def service(name):
    from common import core
    from fastapi import FastAPI

    core.app = FastAPI()
    return runpy.run_path(str(root / "services" / f"{name}-service/app/main.py"))


def test_openapi():
    paths = set()
    for name in "identity student slot allocation attendance complaint report notification".split():
        paths.update(service(name)["app"].openapi()["paths"])
    for path in [
        "/gyms",
        "/allocations",
        "/attendance",
        "/users",
        "/policy",
        "/reports",
        "/notifications",
        "/complaints",
        "/students",
    ]:
        assert path in paths


def test_schedule():
    mod = service("slot")
    validate = mod["validate"]
    gym = dict(opens="06:00", closes="21:00", days=[0, 1])
    validate(gym, dict(start="06:00", end="07:00", days=[1]))
    for start, end, days in [
        ("05:59", "07:00", [0]),
        ("07:00", "06:00", [1]),
        ("20:00", "21:01", [1]),
        ("06:00", "07:00", [2]),
    ]:
        with pytest.raises(mod["HTTPException"]):
            validate(gym, dict(start=start, end=end, days=days))


def test_policy():
    policy = service("attendance")["Policy"]
    assert policy().ABSENT == -10 and policy().EXCUSED == 0
    for x in [dict(days=0), dict(minimum=-1), dict(EXCUSED=-2)]:
        with pytest.raises(ValidationError):
            policy(**x)


def test_domain():
    os.environ["DOMAIN"] = "srmap.edu.in"
    identity = service("identity")
    assert identity["email_of"](" TEST@SRMAP.EDU.IN ") == "test@srmap.edu.in"
    for email in ["test@srmap.edu.in.example.org", "@srmap.edu.in", "x@y@srmap.edu.in"]:
        with pytest.raises(identity["HTTPException"]):
            identity["email_of"](email)
