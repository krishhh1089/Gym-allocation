# GymSlot · SRM University-AP

Independent project under gym work/Gym-allocation. Run commands here. Local acceptance build only. See [release evidence](docs/PRODUCTION-INTEGRATION-REPORT.md) and [security gates](docs/SECURITY.md).

See [live provider and security setup](docs/GO-LIVE.md) for the interactive setup helper, TLS deployment overlay, physical camera check and isolated test instructions.

## Start

Install Docker Compose with v2.24.4 or later for QA overrides, Docker's Linux engine, and Python 3.11+. On a fresh checkout run `python configure.py` once. This creates .env with independent random secrets and refuses to overwrite an existing file. Keep it private. Never regenerate it against an initialized data volume. This working directory is already configured.

1. Run `python tools/providers.py` privately or set GOOGLE_ID, GOOGLE_SECRET and BOOTSTRAP_EMAIL in .env. Choose the designated university super administrator. In Google Cloud register a web OAuth client with redirect URI `http://localhost:18080/api/auth/callback` on this machine. For other deployments use ORIGIN followed by /api/auth/callback. No trailing slash on ORIGIN. Both domain and verified Google Workspace organization must match DOMAIN.
2. For email set SMTP_HOST, SMTP_USER, SMTP_PASSWORD and SMTP_FROM for authenticated STARTTLS on 587 or SMTP_MODE=tls and SMTP_PORT=465 for implicit TLS. Without those settings in-app delivery continues and mail stays queued.
3. Run the following. The configuration check suppresses rendered secrets.

```powershell
docker compose config -q
docker compose build
docker compose up -d --wait --wait-timeout 180
docker compose ps
docker compose logs --tail 30 worker
```

[Portal on this machine](http://localhost:18080) · [Readiness](http://localhost:18000/ready). Local ports 18000–18008 and 18080 avoid the separate existing installation. Default new installs use 8000–8008 and 8080. Override PORT_8000 through PORT_8008 and PORT_8080 in .env. Keep ORIGIN aligned. After an environment change repeat the up command. Restart the frontend after recreating the gateway alone so Nginx resolves its current address. Stop with `docker compose stop` to keep volumes.

## First registration

Sign in with the configured bootstrap address. After first login clear BOOTSTRAP_EMAIL and recreate Identity. In Accounts create trainers and administrators. In People provision students individually or preview a file with columns registration,name,email,department,programme,year,semester,gender. Use user UUIDs for trainer assignments and eligibility. In Facilities create a gym and slot, then configure a registration window with its slot ID. Set seats to the maximum simultaneous membership count for that window. The expires time applies to waiting entries. Times in gym schedules are Indian Standard Time, weekdays Monday 0 through Sunday 6. Leave gender set to any for unrestricted slots.

A student may have one live membership or queue position. A transfer is immediate only when another eligible window has a free seat and no queue. Trainers open today's generated session up to 15 minutes early and scan a live pass. Unopened sessions are cancelled. Finalization is allowed after end time. Reviews retain access until an administrator makes a decision. Revocation requires the appeal deadline to have passed and a fresh low score. See [API notes](docs/API.md).

## Test in isolation

Build the regular images first. Use a local virtual environment with requirements.txt. Fixtures use synthetic accounts in a separate Compose project without published ports. Do not run against production. QA data persists between runs. No external emails are dispatched because the QA worker is omitted.

```powershell
python -m pytest -q tests
$qa = @('compose','-p','gymslotqa','-f','docker-compose.yml','-f','tests/compose.yml')
docker @qa up -d --no-build --wait identity student slot allocation attendance notification complaint report gateway
Get-Content tests/integration/workflow.py | docker @qa exec -T identity python - 100
python -m pytest -q tests/integration/lifecycle.py
docker @qa stop
```

The workflow accepts 100, 500 or 1,000 applicants. It requires at least six, runs a near-daylong test session and should be started well before 23:59 IST. Run lifecycle tests after the workflow. For UI checks run `npm ci` and `npm run build` in frontend. The deployed bundle uses Nginx to proxy /api.
