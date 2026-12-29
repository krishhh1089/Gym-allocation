from common.peers import authenticate
from hashlib import sha256
from secrets import token_hex


def test_caller_scope(monkeypatch):
    token = token_hex(32)
    monkeypatch.setenv("VERIFY_STUDENT", sha256(token.encode()).hexdigest())
    header = "student." + token
    assert authenticate(header, "identity", "/internal/provision") == "student"
    assert not authenticate(header, "identity", "/internal/audit")
    assert not authenticate(header, "identity", "/internal/tick")
    assert not authenticate(header, "report", "/internal/export")
    assert not authenticate(
        "student." + token_hex(32), "identity", "/internal/provision"
    )
    assert not authenticate("worker." + token, "identity", "/internal/tick")
