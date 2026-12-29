"""Check external configuration. No credential values are printed."""

import os, sys
from pathlib import Path
from urllib.parse import urlsplit


def inspect(settings, production=False):
    errors = []

    def require(key):
        val = settings.get(key, "").strip()
        if not val or val in ("GENERATE", "change-me"):
            errors.append("Missing " + key)
        return val

    url = urlsplit(require("ORIGIN"))
    if (
        not url.hostname
        or url.path
        or url.query
        or url.fragment
        or url.username
        or (
            url.scheme != "https"
            and (production or url.hostname not in ("localhost", "127.0.0.1"))
        )
    ):
        errors.append("ORIGIN must be an HTTPS origin except on localhost")
    if not require("GOOGLE_ID").endswith(".apps.googleusercontent.com"):
        errors.append("Check Google web client ID")
    require("GOOGLE_SECRET")
    domain = require("DOMAIN")
    if not production and not require("BOOTSTRAP_EMAIL").lower().endswith("@" + domain):
        errors.append("Check first administrator email")
    if production and settings.get("BOOTSTRAP_EMAIL"):
        errors.append("Clear bootstrap email after initial sign-in")
    for k in ["SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM"]:
        require(k)
    for k in ["JWT_SECRET", "CACHE_PASSWORD", "POSTGRES_PASSWORD"]:
        if len(require(k)) < 32:
            errors.append(k + " must be at least 32 characters")
    if settings.get("SMTP_MODE", "starttls") not in ("starttls", "tls"):
        errors.append("Invalid SMTP_MODE")
    return errors


if __name__ == "__main__":
    source = Path(__file__).resolve().parents[1] / ".env"
    settings = dict(
        line.split("=", 1)
        for line in source.read_text().splitlines()
        if "=" in line and not line.startswith("#")
    )
    settings = {key: v.strip("'") for key, v in settings.items()}
    problems = inspect(settings, "--production" in sys.argv)
    print(
        "\n".join(problems)
        if problems
        else "Configuration checks passed. Live provider tests still required."
    )
    sys.exit(bool(problems))
