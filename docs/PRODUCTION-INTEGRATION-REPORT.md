# Local integration report

**Decision — local acceptance build. University production deployment is pending.**

Docker Desktop Linux, PostgreSQL 16, Redis 7, Python 3.12 images. Compose configuration validated, all application images built, and the 13-container deployment reached healthy state including worker and frontend. Gateway readiness returned true for eight services and Redis. PostgreSQL listed all eight gym databases. Alembic heads queried in the isolated test project were identity_001, student_001, slot_001, allocation_002, attendance_001, notification_001, complaint_001 and report_001. The hardened stack runs each Alembic history from a dedicated migration container. No SQLite verification was used. A fallback PostgreSQL 18 data directory was initialized locally during a Docker outage and was not used for acceptance testing.

## Measured concurrent booking bursts

Each isolated run used a newly created gym, three seats, one registration window, distinct eligible users and simultaneous HTTPX tasks inside the Compose network through the actual gateway. Timings exclude provisioning. P95 uses nearest rank. Ordering violations count mismatches between persisted acceptance sequence and assigned active/waiting status. This does not measure client packet arrival order.

|Requests|Active|Waiting|Failed|Mean seconds|P95 seconds|Requests/s|Excess seats|Order violations|
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|100|3|97|0|5.577|7.263|13.48|0|0|
|500|3|497|0|9.840|15.070|31.82|0|0|

The larger run followed a SQL count/index optimization. These are single local runs under different system loads. They do not establish production capacity. The 1,000 case was initially deferred with 468,836 KiB free host RAM and subsequently exercised. See the hardening addendum below. PostgreSQL lock wait durations were not separately instrumented.

## Tests and findings

* tests/test_contracts.py passed four pytest checks for OpenAPI paths, email domain, schedule boundaries and policy validation. The service entry points are loaded independently for schema checks.
* tests/integration/workflow.py passed for 100 and 500. Creates real QA identities and sessions using the issuance function instead of Google's external consent step. Tests bad OAuth state, role denial, gateway filtering, student provisioning, booking replay, duplicate protection, concurrent cancellation, queue promotion, QR redemption, repeated token denial, duplicate check-in, single ledger entry, complaint lifecycle, in-app delivery, report readiness and post-logout denial. It calls internal worker endpoints deterministically. It does not test real SMTP or camera hardware.
* The initial eight-person run exposed a response preceding transaction commit. Changed dependency teardown to function scope before the successful larger runs.
* Both pytest cases in tests/integration/lifecycle.py passed individually. Fixtures adjust dates inside QA to exercise score correction, review, appeal, early revocation denial, final revocation and atomic promotion. Approved leave offset a -10 entry with +10 and removed the session from eligible scoring. A direct ledger edit failed.
* npm run build passed. Vite reported a bundle above 500 kB. Browser testing exposed a cache invalidation loop on anonymous refresh. After fixing and rebuilding, verified the landing page and facilities empty state at localhost:18080. Signed-in browser journeys remain unverified.
* Subsequent edits added deadline reminders, retained evaluation boundaries, stricter import validation, separate health checks and formatting. The final deployment was rebuilt and health checked. Load numbers above refer to the measured builds. No comprehensive upgrade, failover, sustained-load or external security certification was performed.

## Remaining product gaps
See also [the hardening and load-test addendum](HARDENING-RESULTS.md) for the later 1,000-request runs and provider integration tests.

No automatic recurring report schedules, long-term trend rollups or dedicated weekly/monthly presets. Date ranges cover daily/weekly/monthly extracts. Audit exports cap at 5,000 changes per service. Some filters are irrelevant to certain reports and utilization is a snapshot. Dashboard lists and operational views need pagination, especially the student directory beyond 500. Some forms use UUIDs and require staff to copy identifiers. No Excel import history, row-level database conflict reconciliation or multi-service rollback. Admin-only attendance corrections are supported. Trainers can submit discrepancies. Single-seat transfers are supported with no exchange between students. No reliable checkout, so no completion bonus. Gym closures are dates without separate maintenance categories. No retroactive correction for closures added after finalization. Session rosters show recorded students. Large-scale retention sweeps and recovery from mid-session membership changes need further testing. There is no separate security settings console.
