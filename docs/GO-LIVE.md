# Production gates and provider handover

## Operator setup

The live identity and mail providers are deliberately unconfigured until their owner supplies credentials. The local environment and test projects are separate. Never place live secrets in the source archive, frontend bundle, command history or chat.

1. In an approved university Google Cloud project register a web client for the university's Workspace organization. For this computer register exactly `http://localhost:18080/api/auth/callback`. For production register the HTTPS origin with the same path. Configure the consent audience and authorized domain with the university. Keep the client secret server-side.
2. From the Gym-allocation directory run `python tools/providers.py` in a private interactive console. It prompts for the client ID and secret, a designated @srmap.edu.in bootstrap administrator and SMTP configuration. Select starttls with port 587 or tls with port 465 to match the relay. The SMTP sender must be authorized by the provider. The script preserves existing application credentials. To review missing keys without exposing their values run `python tools/preflight.py`.
3. Check the existing queued notifications before enabling a live mail relay. Set the university-approved PHOTO_HOSTS comma-separated hostname list if using a separate photo server. Only use private institution-controlled media URLs. For initial activation on the local stack use `docker compose up -d --no-deps --wait identity notification`. The worker will process eligible queued mail. The following command checks TLS and SMTP login without sending mail.

```powershell
Get-Content tools/check_smtp.py | docker compose exec -T notification python -
```

4. Verify first Google login and the assigned role using a designated administrator. Clear BOOTSTRAP_EMAIL and recreate Identity. Exercise notification delivery only to an authorized inbox and confirm receipt with the recipient. Test organizational access restrictions with the university. Verify suspended accounts, refresh and logout in the deployed browser.
5. To reproduce the camera test, run `npm ci` and `npm run dev -- --host 127.0.0.1 --port 15174 --strictPort` from frontend. Open http://127.0.0.1:15174/tests/scanner.html. The page feeds a generated QR video into the real scanner and verifies track cleanup. The separate physical-camera button requests video only after a click, reads video dimensions, then stops tracks. Frames stay on the device. The page is excluded from the production build. For final acceptance, have an assigned trainer scan a fresh student pass at a scheduled open session using a permitted physical camera. Verify name, registration, photo and one ledger entry. Confirm replay denial.

## Production deployment

Use a separate production secret store and host. Generate clean deployment credentials and retain them across upgrades. The migration job provisions new runtime users and preserves existing ones. Never replace live PostgreSQL passwords in .env without changing the corresponding server-side roles. For a pre-hardening installation, run `python tools/secure_env.py` once before upgrading. Each service token has a corresponding SHA-256 verifier. Rotate the token and verifier together and recreate the affected services during a maintenance window. Secure the Docker daemon and all local environment files.

Set ORIGIN to the approved HTTPS URL, with no trailing slash. Use a trusted TLS-terminating reverse proxy on the same host forwarding to the loopback frontend port. The proxy must overwrite X-Real-IP from its connection, forward the intended Host, avoid logging query strings and permit at least 75 seconds for upstream reads. Block external access to every backend and data service. The production overlay removes published service/gateway ports, sets HSTS and refuses an HTTP origin. It does not provision DNS or certificates. Validate the frontend port and proxy limits before rollout.

```powershell
python tools/preflight.py --production
docker compose -f docker-compose.yml -f compose.production.yml config -q
docker compose -f docker-compose.yml -f compose.production.yml up --build -d --wait --wait-timeout 240
```

## Verification scope

QA executes isolated PostgreSQL migrations, a signed local OAuth fixture, TLS mail test servers and the REST workflow. It uses an ephemeral signing key and a local mock of the provider exchange only inside the test process. No provider secrets are needed. The QA overlay clears external mail and Google credentials. The test project's Identity container receives the worker test credential solely for driving scheduled operations in an environment with no external ports.

```powershell
python -m pytest -q tests
$qa = @('compose','-p','gymslotqa','-f','docker-compose.yml','-f','tests/compose.yml')
docker @qa up -d --no-build --wait --wait-timeout 200 gateway
Get-Content tests/integration/oidc.py | docker @qa exec -T identity python -
Get-Content tests/integration/workflow.py | docker @qa exec -T identity python - 1000
python -m pytest -q tests/integration/lifecycle.py
docker @qa stop
```

Run QA only on isolated development hosts. Keep application names and Docker projects distinct. The integration suite creates persistent synthetic fixtures and does not remove volumes.
