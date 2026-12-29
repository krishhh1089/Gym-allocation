"""Exercise real TLS sockets with ephemeral local SMTP credentials and no relay."""

import os, runpy, ssl, threading, socketserver
from datetime import datetime, timedelta, timezone
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import rsa
import pytest


@pytest.mark.parametrize("mode", ["tls", "starttls"])
def test_delivery(mode, tmp_path, monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), False)
        .sign(key, hashes.SHA256())
    )
    pem = tmp_path / "cert.pem"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    private = tmp_path / "private.pem"
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(pem, private)
    received = []

    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            conn = self.request
            secure = mode == "tls"
            if secure:
                conn = tls.wrap_socket(conn, server_side=True)
            f = conn.makefile("rb")
            conn.sendall(b"220 localhost\r\n")
            while True:
                line = f.readline()
                if not line:
                    return
                command = line.split()[0].upper()
                if command == b"EHLO":
                    conn.sendall(
                        b"250-localhost\r\n250 AUTH PLAIN\r\n"
                        if secure
                        else b"250-localhost\r\n250 STARTTLS\r\n"
                    )
                elif command == b"STARTTLS":
                    conn.sendall(b"220 ready\r\n")
                    conn = tls.wrap_socket(conn, server_side=True)
                    f = conn.makefile("rb")
                    secure = True
                elif command == b"AUTH":
                    assert secure
                    conn.sendall(b"235 ok\r\n")
                elif command == b"DATA":
                    assert secure
                    conn.sendall(b"354 ready\r\n")
                    received.append(b"".join(iter(f.readline, b".\r\n")))
                    conn.sendall(b"250 ok\r\n")
                elif command == b"QUIT":
                    conn.sendall(b"221 bye\r\n")
                    return
                else:
                    conn.sendall(b"250 ok\r\n")

    with socketserver.TCPServer(("127.0.0.1", 0), Handler) as srv:
        for k, v in dict(
            SSL_CERT_FILE=str(pem),
            SERVICE="notification",
            ORIGIN="http://localhost",
            PASSWORD="unused",
            SMTP_MODE=mode,
            SMTP_HOST="localhost",
            SMTP_PORT=str(srv.server_address[1]),
            SMTP_USER="test",
            SMTP_PASSWORD="test",
            SMTP_FROM="local@example.invalid",
        ).items():
            monkeypatch.setenv(k, v)
        mod = runpy.run_path(
            str(
                Path(__file__).resolve().parents[1]
                / "services/notification-service/app/main.py"
            )
        )
        thread = threading.Thread(target=srv.handle_request, daemon=True)
        thread.start()
        mod["send"]("sink@example.invalid", "local verification", "qa")
        thread.join(timeout=10)
        assert (
            len(received) == 1
            and b"local verification" in received[0]
            and b"Message-ID: <qa@gymslot.srmap.edu.in>" in received[0]
        )
