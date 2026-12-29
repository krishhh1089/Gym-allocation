# GymSlot delivery plan and evidence
0. Empty workspace, no Git history, documents, tests or code. Preserve supplied brief as REQUIREMENTS.md. Use a shared Python runtime for consistent REST authentication and transaction handling, with independent service routes and versioned schemas.
1. Generate Compose, isolated roles, pinned images and migrations. Check config, startup and ownership.
2. Provision identities and verify Google sign-in, session invalidation and roles.
3. Protect academic fields and validate batch imports.
4. Validate facility schedules, closures and assignments.
5. Serialize booking and promotion per slot. Test ordering, retries and saturation.
6. Validate timed attendance against assignment and membership, prevent duplicates.
7. Record ledger adjustments and evaluate normalized retention with appeals.
8. Persist notification delivery and retry state.
9. Restrict complaint threads and track transitions.
10. Export authorized service snapshots.
11. Restrict gateway routes, rate and body size.
12. Schedule durable work with service-owned locking.
13. Build responsive public and role-specific React views. Typecheck and bundle.
14. Exercise real PostgreSQL migrations and Docker readiness.
15. Exercise HTTP workflows, contention and negative authorization cases.
16. Document operations, evidence, gaps and launch risks.
## Phase outcomes

See [implementation inventory](PROJECT-STATUS.md) for phase 0–15 file additions, decisions and first checks. The final target is the independent Gym-allocation project in gym work, per user direction. No changes were pushed.

* Phases 1–10 modified common/core.py for commit timing, allocation/app code for indexed capacity checks, protected transfers and review reminders, and student/app code for import domain checks. Added allocation migration 002. Eight migrations verified on PostgreSQL 16. Load tests showed no excess seats or FCFS mismatches in the two measured bursts.
* Phases 11–13 modified gateway, worker, frontend Dockerfiles and code, Nginx logging and Compose health checks. Corrected signed-out React Query cache invalidation. All 13 containers reached healthy state. Verified landing and facilities screens. OAuth, SMTP and camera remain unverified.
* Phases 14–15 added tests/test_contracts.py and tests/integration/lifecycle.py. Four contract/unit checks and two lifecycle cases passed, alongside the 100 and 500 client HTTP workflows. QA stopped with volumes preserved.
* Phase 16 created README.md, system-architecture.md, 03-database.md, docs/API.md, docs/SECURITY.md and docs/PRODUCTION-INTEGRATION-REPORT.md. Review those reports for measured results and remaining requirements. This is a local acceptance build.

## Production follow-up

* Added common/peers.py, database/Dockerfile, database/migrate.py, compose.production.yml, infrastructure/edge.conf, tools/{secure_env,preflight,providers,check_smtp,package_source}.py and docs/{GO-LIVE,HARDENING-RESULTS}.md. Updated Docker Compose, service Dockerfiles, requirements, credential configuration, gateway, worker, common runtime, identity, notification, student and allocation code. Database runtime roles and peer caller scopes are separated. Redis denied an unauthenticated request.
* Added frontend/src/scanner.ts and frontend/tests/scanner.{html,tsx}. Modified frontend/src/main.tsx, Nginx headers, npm manifest and lockfile. Generated QR video was decoded once in a browser and tracks stopped. Physical camera activation has not been authorized.
* Added tests/integration/oidc.py and tests/test_{mail,scopes,uploads}.py. Updated the QA overlay and workflow to separate provider settings and track retries. Nine tests passed. Signed OIDC and local TLS SMTP fixtures passed. One intermediate load test had five transport failures. The repeat served all 1,000 applicants with zero failures, overbooking or ordering violations and no retry. See HARDENING-RESULTS.md for latency and scope.
* Upgraded pinned dependencies after checking advisories. Verified the final images with the signed OIDC fixture, all eight migration heads and a 20-applicant end-to-end smoke test. Three active, 17 waiting, no errors, retries or order violations. The dependency-only build was not used for the timed 1,000 run.
* Production status remains pending external Google, SMTP, physical camera, TLS edge and operational acceptance. Local setup details are in docs/GO-LIVE.md.
