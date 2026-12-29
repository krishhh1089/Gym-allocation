"""Interactive local setup. Run from a private terminal, never paste secrets in chat."""

from getpass import getpass
from pathlib import Path
import os, sys
from tempfile import NamedTemporaryFile
from preflight import inspect


def main():
    path = Path(__file__).resolve().parents[1] / ".env"
    lines = path.read_text(encoding="utf-8").splitlines()
    data = dict(
        line.split("=", 1) for line in lines if "=" in line and not line.startswith("#")
    )
    if not sys.stdin.isatty():
        raise SystemExit("Run inside a private interactive terminal")
    print("Google web application redirect URI", data["ORIGIN"] + "/api/auth/callback")
    print("Press Enter to keep a current value. Secret input is hidden.")
    changes = {}
    for k in (
        "GOOGLE_ID",
        "GOOGLE_SECRET",
        "BOOTSTRAP_EMAIL",
        "SMTP_HOST",
        "SMTP_MODE",
        "SMTP_PORT",
        "SMTP_USER",
        "SMTP_PASSWORD",
        "SMTP_FROM",
    ):
        ask = getpass if k in ("GOOGLE_SECRET", "SMTP_PASSWORD") else input
        v = ask(k + " > ").strip()
        if not v:
            continue
        if any(ch in v for ch in ("\n", "\r", "'", "\\")):
            raise SystemExit(
                "Use a dotenv editor for values with quotes, line breaks or backslashes"
            )
        changes[k] = v
    if not changes:
        return
    values = {k: v.strip("'") for k, v in data.items()} | changes
    errors = inspect(values)
    if errors:
        raise SystemExit("\n".join(errors))
    port = int(values.get("SMTP_PORT", 587))
    if not 1 <= port <= 65535:
        raise SystemExit("Invalid port")
    if input("Write these settings to the private project .env? [y/N] ").lower() != "y":
        return
    unchanged = [line for line in lines if line.split("=", 1)[0] not in changes]
    with NamedTemporaryFile(
        "w", dir=path.parent, prefix=".env.", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(
            "\n".join(unchanged + [f"{k}='{v}'" for k, v in changes.items()]) + "\n"
        )
    os.replace(tmp.name, path)
    print(
        "Saved. Apply with docker compose up -d --no-deps --wait identity notification."
    )


if __name__ == "__main__":
    main()
