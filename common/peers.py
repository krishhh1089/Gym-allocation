"""Service authentication. Each caller holds only its own high-entropy credential.
Receivers store fingerprints and authorize the caller per endpoint.
"""

import hashlib
import hmac
import os

services = (
    "identity student slot allocation attendance notification complaint report".split()
)
principals = services + ["worker"]


def allowed(caller, target, action):
    if target not in services or caller not in principals:
        return False
    if action in ("tick", "deliver"):
        return caller == "worker"
    if action == "audit":
        return caller == "report"
    if action == "export":
        return caller == "report" or (caller == "attendance" and target == "slot")
    return caller in {
        ("identity", "user"): {
            "slot",
            "allocation",
            "attendance",
            "notification",
            "complaint",
        },
        ("identity", "provision"): {"student"},
        ("student", "profile"): {"allocation", "attendance"},
        ("slot", "slot"): {"allocation", "attendance"},
        ("allocation", "verify"): {"attendance"},
        ("allocation", "roster"): {"attendance"},
        ("attendance", "score"): {"allocation"},
        ("notification", "notice"): set(services),
    }.get((target, action), set())


def credential(caller):
    return caller + "." + os.environ["PEER_TOKEN"]


def authenticate(header, target, path):
    name, _, token = header.partition(".")
    action = path.split("/")[2] if path.startswith("/internal/") else ""
    if not allowed(name, target, action) or len(token) != 64:
        return None
    expected = os.environ.get("VERIFY_" + name.upper(), "")
    if not hmac.compare_digest(hashlib.sha256(token.encode()).hexdigest(), expected):
        return None
    return name
