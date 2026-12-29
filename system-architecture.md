# Runtime architecture

React 18 and Vite build an SPA served by unprivileged Nginx. Only /api is proxied to the allowlisted FastAPI gateway. The gateway forwards selected headers, limits body size to 2.5 MB and assigns request UUIDs. Backend services authorize independently through the live Identity API. Redis holds expiring opaque passes and scheduling leases. Docker DNS resolves internal routes. Service ports bind to loopback for local operation.

## Ownership

Identity owns accounts, Google subject links, OAuth state and refresh sessions. Student owns registration and photo approvals. Slot owns facilities, schedules, closure dates and capacity. Allocation owns registration windows, the membership state machine and appeals. Attendance owns IST session state, scores and leave. Complaint owns tickets and their comments. Notification receives deduplicated outbox events and manages SMTP attempts. Report stores asynchronous snapshots assembled over REST.

Shared SQLAlchemy transaction, HTTP, audit and authorization helpers live in common to keep service entry points aligned. Each image copies its own app, migrations and the common runtime. A one-shot migration job applies all service histories before the runtime services start. Each application uses a restricted runtime login. Peer credentials are distinct and checked against explicit caller and operation permissions. Redis requires authentication. No service queries a peer database. Student provisioning calls Identity first and may leave a provisioned account if the local commit fails. Retry using the same email and reconcile unmatched accounts.

## Consistency

New applications take a transaction advisory lock for the identity, then the slot. A unique live membership constraint covers active, review and waiting states. Acceptance occurs inside the slot lock. Sequence ordering is independent of client clocks. Cancellation and revocation promote the first eligible queued member in the same local transaction. A failed eligibility lookup rolls back the release. Transfers lock both slots in sorted order. Capacity never decreases in place. Concurrent configuration changes across services still need operational coordination.

Worker polling uses Redis leases and service-owned transactions. Session creation is unique per date and slot. Outbox rows use SKIP LOCKED and destination deduplication. Report jobs retry three times, SMTP five, outbox six. Inspect worker JSON logs, Redis failures and service job records for exhausted attempts. SMTP can duplicate after a crash between sending and committing. Leases are time limited. Database constraints and locks are the final duplicate barrier.
