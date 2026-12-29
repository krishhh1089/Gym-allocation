"""Verify TLS and SMTP authentication inside Notification, without sending mail."""

import os, ssl, smtplib, sys

env = os.environ
if not all(
    env.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM")
):
    sys.exit("SMTP settings missing")
context = ssl.create_default_context()
host, port = env["SMTP_HOST"], int(env["SMTP_PORT"])
try:
    if env["SMTP_MODE"] == "tls":
        conn = smtplib.SMTP_SSL(host, port, timeout=10, context=context)
    elif env["SMTP_MODE"] == "starttls":
        conn = smtplib.SMTP(host, port, timeout=10)
        conn.starttls(context=context)
    else:
        sys.exit("Unsupported mode")
    with conn:
        conn.login(env["SMTP_USER"], env["SMTP_PASSWORD"])
        assert conn.noop()[0] == 250
except Exception as exc:
    sys.exit("SMTP verification failed. " + type(exc).__name__)
print("SMTP TLS and account authentication passed. No message sent.")
