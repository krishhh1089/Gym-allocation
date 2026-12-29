"""Extend a local .env without displaying or overwriting existing credentials."""

from pathlib import Path
from hashlib import sha256
from secrets import token_hex
import os

root = Path(__file__).resolve().parents[1]


def extend():
    path = root / ".env"
    data = dict(
        line.split("=", 1)
        for line in path.read_text().splitlines()
        if "=" in line and not line.startswith("#")
    )
    additions = []
    for key in (
        ["CACHE_PASSWORD"]
        + [
            n.upper() + "_API_PASSWORD"
            for n in "identity student slot allocation attendance notification complaint report".split()
        ]
        + [
            "PEER_" + n.upper()
            for n in "identity student slot allocation attendance notification complaint report worker".split()
        ]
    ):
        token = data.get(key) or token_hex(32)
        if key not in data:
            additions.append(f"{key}={token}")
        if key.startswith("PEER_"):
            fingerprint = "VERIFY_" + key[5:]
            digest = sha256(token.encode()).hexdigest()
            if fingerprint not in data:
                additions.append(f"{fingerprint}={digest}")
            elif data[fingerprint] != digest:
                raise ValueError("Mismatched fingerprint for " + key)
    if additions:
        with path.open("a") as f:
            f.write("\n" + "\n".join(additions) + "\n")
    if os.name == "posix":
        path.chmod(0o600)


if __name__ == "__main__":
    extend()
