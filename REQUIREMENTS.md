# MASTER PROJECT PROMPT — GYMSLOT

## 1. ROLE AND OBJECTIVE

Act as a senior full-stack engineer, distributed systems architect, DevOps engineer, database architect, security engineer, and UI/UX designer.

Build a complete, production-oriented web application called **GymSlot — Gym Slot Allocation & Attendance Management Portal** for SRM University-AP.

The application must digitize the university's gym operations, automate slot allocation, track student attendance, reward regular and punctual gym members, reclaim underutilized memberships, and allocate vacant slots fairly to new students.

Do not build a simple demonstration application. Build a maintainable, secure, scalable, properly tested system with real backend functionality.

If an existing repository is available, inspect it thoroughly before making changes. Preserve working functionality and continue from the existing implementation instead of unnecessarily rebuilding everything.

---

# 2. PROBLEM STATEMENT

University gyms have limited capacity and a large number of students requesting access.

The current manual management approach creates problems such as:

- Unfair slot allocation.
- Students reserving slots but not attending regularly.
- Overcrowding.
- Manual attendance registers.
- Unauthorized gym access.
- Difficulty tracking punctuality and absences.
- Poor utilization of available gym capacity.
- Lack of transparency in membership allocation.
- Difficulty managing student complaints.
- Manual report preparation.

GymSlot must solve these problems through a centralized digital platform.

---

# 3. TECHNOLOGY STACK

## Frontend

- React 18
- TypeScript
- Vite
- Tailwind CSS
- Zustand for authentication and application state
- TanStack Query for server-state management
- Axios for API communication
- React Router
- Lucide icons
- QR code generation and camera scanning libraries

Use a pure React SPA. Do not introduce Next.js.

## Backend

- Python 3.11+
- FastAPI
- SQLAlchemy 2.x asynchronous ORM
- Pydantic
- Alembic database migrations
- HTTPX for inter-service REST communication
- Uvicorn

## Database and Infrastructure

- PostgreSQL 16
- Redis 7
- Docker
- Docker Compose
- Database-per-Service architecture
- Persistent Docker volumes
- Internal Docker networking

## Authentication

- Google OAuth 2.0 / OpenID Connect
- JWT access tokens
- Secure session management
- Role-Based Access Control (RBAC)
- SRM university email domain restriction

## Testing

- Pytest
- HTTPX
- PostgreSQL integration tests
- API contract tests
- End-to-end workflow tests
- Concurrency and load tests

## Architecture

Use eight independently deployable backend microservices, an API Gateway, and background workers.

Use REST APIs for inter-service communication.

Do not introduce Kafka or unnecessary message broker infrastructure.

Kubernetes is optional as a later deployment milestone. Complete and verify Docker Compose first.

---

# 4. SYSTEM ARCHITECTURE

The application must follow this architecture:

Users → React Frontend → API Gateway → Backend Microservices → Service-Owned Databases

The eight microservices are:

| Service | Host Port | Database |
|---|---:|---|
| Identity Service | 8001 | gym_identity |
| Student Service | 8002 | gym_student |
| Slot Service | 8003 | gym_slot |
| Allocation Service | 8004 | gym_allocation |
| Attendance Service | 8005 | gym_attendance |
| Notification Service | 8006 | gym_notification |
| Complaint Service | 8007 | gym_complaint |
| Report Service | 8008 | gym_report |

API Gateway: Port 8000.

Each backend container may use internal port 8000.

Use one PostgreSQL server with eight logically independent databases and appropriate service-specific credentials and permissions.

Each service must own its data.

Rules:

- No cross-database foreign keys.
- No cross-service database joins.
- No direct access to another service's database.
- Use UUID references for cross-service relationships.
- Use REST APIs to retrieve information from other services.
- Use explicit timeouts and safe retry mechanisms.
- Use idempotency for critical operations.
- Maintain consistent API response and error conventions.

---

# 5. USER ROLES

Implement four primary roles.

## STUDENT

Students can:

- Log in using their university Google account.
- View and manage permitted profile information.
- Browse gym facilities and available slots.
- Apply for gym membership.
- Book available slots.
- Join waiting lists.
- View their waiting-list position.
- View their digital QR gym pass.
- View attendance history.
- View earned and deducted points.
- View membership retention status.
- Submit absence exemption requests.
- Submit membership appeals.
- Receive notifications.
- Submit complaints.
- Request slot transfers where permitted.

## TRAINER

Trainers can:

- View assigned gyms and schedules.
- Open and close attendance sessions.
- Scan student QR codes.
- Verify student identity and profile photo.
- Record manual attendance.
- View session attendance rosters.
- Report attendance discrepancies.
- Submit authorized attendance corrections.
- View gym announcements.

Trainers must not arbitrarily modify membership points or allocate additional seats.

## ADMIN

Administrators can:

- Manage student records.
- Import student records through Excel or CSV.
- Manage gyms.
- Create and modify slots.
- Configure slot capacity.
- Assign trainers.
- Manage registration windows.
- Configure attendance scoring policies.
- Review absence exemptions.
- Evaluate membership retention.
- Review low-scoring members.
- Approve or reject membership appeals.
- Revoke memberships according to policy.
- Manage complaints.
- Publish announcements.
- Generate reports.
- View audit logs.

## SUPER_ADMIN

Super administrators can:

- Manage administrator accounts.
- Assign and revoke roles.
- Configure system-wide policies.
- Access authorized administrative functions.
- Manage security and operational settings.
- Review platform-wide audit records.

All authorization must be enforced by backend APIs, not only by frontend route guards.

---

# 6. IDENTITY SERVICE

Directory: services/identity-service/

Database: gym_identity

Port: 8001

Purpose: Manage authentication, authorization, user identities, roles, and sessions.

Implement:

- Google OAuth 2.0 login.
- OpenID Connect identity verification.
- University email domain allowlist, defaulting to @srmap.edu.in.
- Administrator-controlled account provisioning.
- JWT issuance.
- Token expiry.
- Secure refresh token handling where supported.
- Session tracking.
- Logout and session revocation.
- Account suspension.
- Role assignment and removal.

Suggested models:

- User
- ExternalIdentity
- Role
- UserRole
- AuthSession

Suggested APIs:

- GET /auth/login
- GET /auth/callback
- POST /auth/logout
- POST /auth/refresh
- GET /auth/me
- POST /users
- GET /users
- GET /users/{id}
- PATCH /users/{id}
- POST /users/{id}/roles
- DELETE /users/{id}/roles/{role}

Follow existing API contracts if the service is already implemented.

Security requirements:

- Validate OAuth state.
- Validate OIDC issuer, audience, signature, expiry and verified email.
- Never hardcode OAuth credentials.
- Use secure cookies where appropriate.
- Prevent unauthorized account creation.
- Enforce suspended account restrictions.
- Ensure revoked sessions are rejected across protected services.
- Prefer asymmetric JWT signing for production deployments, with verification keys distributed to services.

---

# 7. STUDENT SERVICE

Directory: services/student-service/

Database: gym_student

Port: 8002

Purpose: Manage official student information.

Student profile fields:

- Student UUID.
- Identity user UUID.
- SRM registration number.
- Full name.
- University email.
- Department.
- Programme.
- Academic year.
- Semester.
- Phone number.
- Emergency contact, if required.
- Profile photo.
- Account status.
- Created and updated timestamps.

Implement:

- Student profile provisioning.
- Unique registration numbers.
- Unique identity association.
- Profile retrieval.
- Authorized profile updates.
- Student search.
- Pagination and filtering.
- Profile photo change approval workflow.
- Bulk Excel/CSV student import.
- Row-level import validation.
- Duplicate detection.
- Import preview and error reporting.

Students must not modify official registration numbers, names, departments, or other protected academic information without administrative approval.

Suggested APIs:

- POST /students
- GET /students
- GET /students/me
- PATCH /students/me
- GET /students/{id}
- PATCH /students/{id}
- PATCH /students/{id}/status
- POST /students/me/photo-request
- PATCH /students/{id}/photo-request/{request_id}
- POST /students/import
- GET /students/import/{id}

---

# 8. SLOT SERVICE

Directory: services/slot-service/

Database: gym_slot

Port: 8003

Purpose: Manage gym facilities, operating hours, slot configurations, and trainer assignments.

Support multiple university gym facilities.

Administrators must be able to configure:

- Gym name.
- Location.
- Operating days.
- Opening and closing times.
- Slot start and end times.
- Maximum capacity.
- Gender eligibility where applicable.
- Active/inactive status.
- Trainer assignments.
- Holiday closures.
- Maintenance closures.
- Recurring weekly schedules.

Suggested models:

- Gym
- Slot
- SlotSchedule
- TrainerAssignment
- FacilityClosure

Example slot:

Gym: Campus Gym

Time: 6:00 AM – 7:00 AM

Capacity: 30 students

Slot Service defines the slot and its configured capacity.

Allocation Service determines which students receive memberships.

Suggested APIs:

- GET /gyms
- POST /gyms
- PATCH /gyms/{id}
- GET /slots
- POST /slots
- GET /slots/{id}
- PATCH /slots/{id}
- POST /slots/{id}/schedules
- POST /slots/{id}/trainers

Prevent invalid timings, overlapping configurations where prohibited, and unsafe capacity reductions.

---

# 9. ALLOCATION SERVICE

Directory: services/allocation-service/

Database: gym_allocation

Port: 8004

Purpose: Manage gym membership allocation, waiting lists, registration windows, transfers, and membership revocation.

## 9.1 Mandatory FCFS Policy

New gym memberships must be allocated using First Come, First Served.

Example:

A gym slot has capacity for 30 students.

The first 30 eligible accepted booking requests receive memberships.

Subsequent eligible requests enter a waiting list.

If an existing member leaves or is removed, the earliest eligible waiting applicant receives the available seat.

Do not use points to prioritize new applicants.

## 9.2 Registration Windows

Administrators configure:

- Registration opening time.
- Registration closing time.
- Eligible students.
- Eligible gym facilities.
- Available membership capacity.

Reject unauthorized or out-of-window booking requests.

## 9.3 Concurrency Protection

Hundreds of students may attempt to reserve the same slot simultaneously.

Implement:

- PostgreSQL transactions.
- SELECT FOR UPDATE row-level locking or equivalent safe concurrency control.
- Persistent server-assigned request ordering.
- Deterministic FCFS ordering.
- Unique constraints.
- Idempotency keys.
- Atomic capacity updates.
- Duplicate allocation prevention.

The ordering must be based on valid requests accepted by the server, not client-device timestamps.

Never allocate more memberships than the configured capacity.

## 9.4 Waiting List

Support:

- Persistent waiting-list entries.
- Queue position.
- Cancellation.
- Automatic promotion.
- Eligibility revalidation.
- Expired request handling.
- Notification after promotion.

Waitlist promotion must be atomic and concurrency-safe.

## 9.5 Membership Lifecycle

Support states such as:

- ACTIVE
- WAITLISTED
- CANCELLED
- UNDER_REVIEW
- REVOKED
- EXPIRED

Maintain historical allocation records.

## 9.6 Slot Transfers

Implement protected slot transfer requests if permitted by university policy.

Validate both students' eligibility and prevent transfers from bypassing FCFS fairness or capacity restrictions.

## 9.7 Digital QR Pass

Generate secure, expiring QR pass tokens associated with valid active memberships.

QR tokens must not contain unnecessary personal information.

Use signed tokens or cryptographically secure opaque tokens.

Do not rely on an unsigned SHA-256 hash as proof of authenticity.

Suggested models:

- RegistrationWindow
- SlotAllocation
- WaitlistEntry
- SlotTransferRequest
- MembershipEvaluation
- MembershipReview
- MembershipAppeal

Suggested APIs:

- POST /windows
- GET /windows/active
- POST /allocations
- GET /allocations/my
- POST /allocations/{id}/cancel
- GET /waitlist/me
- POST /transfers
- PATCH /transfers/{id}/accept

---

# 10. ATTENDANCE SERVICE

Directory: services/attendance-service/

Database: gym_attendance

Port: 8005

Purpose: Track gym attendance, verify QR passes, calculate attendance points, and maintain attendance history.

## 10.1 QR Attendance Workflow

1. Student receives an active gym membership.
2. Allocation Service issues a secure QR pass token.
3. React frontend renders the QR code.
4. Trainer opens the scanner page.
5. Trainer scans the student's QR code.
6. Frontend submits the scanned token to Attendance Service.
7. Attendance Service validates the token and active allocation.
8. Attendance Service verifies the facility, session, timing and eligibility.
9. Attendance is recorded in PostgreSQL.
10. Trainer receives a verification result.

Support validation results such as:

- VALID_AND_ELIGIBLE
- EXPIRED_PASS
- INVALID_PASS
- WRONG_FACILITY
- WRONG_SLOT_TIME
- ALREADY_CHECKED_IN
- INACTIVE_MEMBERSHIP

## 10.2 QR Security

Implement:

- Short-lived QR tokens.
- Dynamic QR refresh where appropriate.
- Server-side verification.
- Replay protection.
- Duplicate attendance prevention.
- Active membership verification.
- Trainer authorization.
- Trainer facility and session assignment validation.

Do not trust information displayed by the student frontend.

## 10.3 Manual Attendance

Allow authorized trainers to manually record attendance using a student's registration number.

Require a reason and maintain an audit record.

## 10.4 Attendance Tracking

Store:

- Student ID.
- Allocation ID.
- Attendance session ID.
- Scheduled start time.
- Actual check-in time.
- Check-out time, if supported.
- Attendance status.
- Trainer ID.
- Verification method.
- Created timestamp.

Attendance statuses:

- PRESENT
- LATE
- ABSENT
- EXCUSED

Only mark students absent after the relevant session is finalized.

Do not penalize students for cancelled sessions, university holidays, approved leave, or facility closures.

## 10.5 Attendance Corrections

Allow authorized administrators to correct attendance records with mandatory reasons and audit history.

---

# 11. POINTS-BASED MEMBERSHIP RETENTION SYSTEM

This is a core differentiating feature of GymSlot.

The system must use a hybrid allocation policy:

**Existing members retain their memberships based on attendance performance.**

**New applicants receive available memberships through FCFS.**

## 11.1 Configurable Points Policy

Suggested initial scoring:

| Attendance event | Points |
|---|---:|
| On-time arrival | +5 |
| Arrival within grace period | +2 |
| Late arrival beyond grace period | 0 |
| Verified full-session completion | +2 |
| Unexcused absence | -10 |
| Approved medical leave | 0 |
| Approved academic leave | 0 |
| Cancelled session | 0 |

These are suggested defaults, not finalized university policies.

Administrators must be able to configure:

- Points for each event.
- On-time cutoff.
- Grace period.
- Evaluation duration.
- Minimum retention threshold.
- Minimum number of eligible sessions.
- Appeal duration.

Do not award full-session completion points unless reliable check-out or equivalent verification is implemented.

## 11.2 Point Ledger

Maintain an immutable point transaction ledger.

Each transaction includes:

- Transaction ID.
- Student ID.
- Allocation ID.
- Attendance record ID.
- Event type.
- Points awarded or deducted.
- Reason.
- Policy version.
- Evaluation period.
- Timestamp.
- Created by.
- Idempotency key.

Do not simply maintain an editable total points column without transaction history.

Corrections must use compensating transactions.

## 11.3 Membership Evaluation

At the end of each configurable evaluation period:

1. Identify active gym members.
2. Calculate each member's accumulated points.
3. Exclude approved exemptions and cancelled sessions.
4. Consider the number of eligible sessions.
5. Compare the score against the retention policy.
6. Identify students with insufficient performance.
7. Generate membership review records.
8. Notify affected students.
9. Allow appeals and attendance corrections.
10. Finalize membership retention or revocation.

Use a normalized scoring method or equivalent fair comparison when students have different numbers of eligible sessions.

Do not automatically penalize newly admitted students for sessions before their membership began.

## 11.4 Example

Student A:

- 15 on-time arrivals = +75.
- 3 grace-period arrivals = +6.
- 2 unexcused absences = -20.

Total = 61 points.

Student B:

- 5 on-time arrivals = +25.
- 10 unexcused absences = -100.

Total = -75 points.

Student B may become eligible for membership revocation according to the configured retention policy.

## 11.5 Vacancy Reallocation

When a membership is permanently revoked:

1. Allocation Service releases the occupied capacity.
2. Retrieve the earliest eligible waiting applicant.
3. Allocate the available seat atomically.
4. Update the waiting-list status.
5. Issue the new member's QR pass.
6. Notify the new member.

Do not rank new applicants using previous membership scores.

## 11.6 Ownership

Attendance Service owns:

- Attendance records.
- Punctuality classification.
- Point transactions.
- Attendance scoring policies.

Allocation Service owns:

- Membership retention decisions.
- Membership review and appeal lifecycle.
- Membership revocation.
- FCFS waitlist promotion.

Notification Service owns:

- Student alerts.

Report Service owns:

- Aggregated attendance and retention reports.

Preserve service boundaries.

---

# 12. NOTIFICATION SERVICE

Directory: services/notification-service/

Database: gym_notification

Port: 8006

Implement:

- In-app notifications.
- Email notifications.
- Notification templates.
- Announcements.
- Read/unread status.
- Delivery status.
- Durable delivery jobs.
- Bounded retries.
- Deduplication.

Notification events:

- Slot allocation confirmed.
- Waiting-list entry created.
- Waiting-list promotion.
- Membership cancelled.
- Points awarded.
- Points deducted.
- Low-score warning.
- Membership review initiated.
- Appeal deadline approaching.
- Membership retained.
- Membership revoked.
- Gym closure.
- Complaint status updated.

Suggested models:

- Notification
- NotificationTemplate
- NotificationJob
- Announcement

Suggested APIs:

- POST /notifications
- GET /notifications/me
- PATCH /notifications/{id}/read
- POST /templates
- POST /announcements
- GET /announcements/active

Use durable job records to avoid losing notifications during service restarts.

---

# 13. COMPLAINT SERVICE

Directory: services/complaint-service/

Database: gym_complaint

Port: 8007

Allow students to submit complaints concerning:

- Broken equipment.
- Gym cleanliness.
- Maintenance.
- Slot disputes.
- Attendance discrepancies.
- Staff conduct.
- Safety concerns.
- Other feedback.

Implement:

- Complaint creation.
- Category.
- Priority.
- Description.
- Staff assignment.
- Threaded comments.
- Status tracking.
- Resolution history.
- Satisfaction feedback.

Complaint statuses:

SUBMITTED → UNDER_REVIEW → IN_PROGRESS → RESOLVED → CLOSED

Support rejected complaints with appropriate reasons.

Enforce student ownership and staff authorization.

Protect sensitive complaints from unauthorized access.

---

# 14. REPORT SERVICE

Directory: services/report-service/

Database: gym_report

Port: 8008

Provide administrative analytics and downloadable reports.

Reports:

- Student allocation roster.
- Daily attendance report.
- Weekly attendance report.
- Monthly attendance report.
- Gym capacity utilization.
- Peak-hour analysis.
- Waiting-list report.
- Student punctuality report.
- Membership points report.
- Low-score membership report.
- Membership revocation history.
- Complaint summary.
- Trainer activity report.
- Administrative audit logs.

Support:

- CSV export.
- Excel export where required.
- Date range filtering.
- Gym filtering.
- Slot filtering.
- Department filtering.
- Asynchronous report generation.
- Secure report downloads.

Retrieve source data through authorized service APIs.

Do not perform cross-database joins.

Audit logs must record:

- Actor.
- Action.
- Resource.
- Previous values.
- Updated values.
- Reason.
- Timestamp.

Use append-only audit records with appropriate access controls.

---

# 15. API GATEWAY

Directory: gateway/api-gateway/

Port: 8000

Implement a central API entry point.

The frontend must not need to know all eight backend service addresses.

Gateway responsibilities:

- Route requests to the correct microservice.
- Validate request size.
- Apply rate limiting.
- Manage CORS.
- Forward authentication information securely.
- Add correlation/request IDs.
- Apply request timeouts.
- Return consistent error responses.
- Support health and readiness endpoints.
- Provide structured access logs.

Use Docker service names for internal communication.

Example:

Frontend → Gateway → Allocation Service

Never expose internal-only administrative endpoints unnecessarily.

Each backend service must still enforce its own authentication and authorization.

---

# 16. BACKGROUND WORKERS

Directory: workers/background-worker/

Implement reliable scheduled and asynchronous jobs.

Responsibilities:

- Generate recurring attendance sessions.
- Finalize completed sessions.
- Identify unexcused absences.
- Calculate attendance point transactions.
- Run membership evaluation.
- Process approved membership revocations.
- Recover incomplete waitlist promotions.
- Retry failed notifications.
- Generate scheduled reports.
- Clean expired QR tokens and sessions where appropriate.

Use durable database job queues or an appropriate Redis-backed job mechanism consistent with the existing architecture.

Jobs must support:

- Idempotency.
- Retry limits.
- Failure tracking.
- Concurrency protection.
- Recovery after worker restart.
- Structured logging.

Avoid duplicate execution when multiple worker instances run simultaneously.

---

# 17. FRONTEND DESIGN

Build a professional, responsive university gym management portal.

## Visual Identity

Design concept: Tactile University Stationery.

- Collegiate green: #2e4a3e.
- Warm parchment backgrounds.
- Zilla Slab typography for headings.
- Clean readable body typography.
- Ticket-style gym passes.
- Folder-inspired navigation.
- Minimal, professional interface.

Avoid excessive animations, unnecessary gradients, generic dashboard clutter, and decorative elements that reduce usability.

Support desktop, tablet, and mobile.

## Public Pages

- Landing page.
- About GymSlot.
- Gym facilities.
- Gym rules.
- Frequently asked questions.
- Google login.

## Student Dashboard

- Student profile.
- Active membership.
- Gym name and slot timing.
- Digital QR pass.
- Current points.
- Attendance percentage.
- Points history.
- Membership retention status.
- Slot browser.
- Waiting-list position.
- Transfer requests.
- Attendance history.
- Exemption requests.
- Membership appeals.
- Notifications.
- Complaints.

## Trainer Dashboard

- Assigned gym.
- Today's schedule.
- QR camera scanner.
- Student verification card.
- Student photo and registration number.
- Manual attendance desk.
- Live attendance roster.
- Attendance corrections.
- Session summary.

## Admin Dashboard

- Total registered students.
- Active memberships.
- Available capacity.
- Waiting-list count.
- Daily attendance.
- Gym utilization.
- Low-scoring students.
- Membership review queue.
- Pending appeals.
- Gym management.
- Slot configuration.
- Trainer management.
- Registration windows.
- Points policy configuration.
- Bulk student import.
- Complaints management.
- Report generation.
- Audit logs.

Implement loading, empty, error, and success states.

Use real backend APIs. Do not present hardcoded dashboard statistics as live data.

---

# 18. DOCKER AND CONTAINERIZATION

Create an independent Dockerfile for every backend microservice.

Each Dockerfile must:

- Use an appropriate Python base image.
- Install pinned dependencies.
- Copy application source code.
- Use efficient image layers.
- Run as a non-root user.
- Start FastAPI using Uvicorn.
- Expose internal port 8000.
- Support health checks.
- Avoid embedding credentials.

Create Dockerfiles for the API Gateway, frontend deployment and background worker where applicable.

Create docker-compose.yml defining:

- PostgreSQL 16.
- Redis 7.
- Eight backend microservices.
- API Gateway.
- Background worker.
- Frontend, where appropriate.
- Internal networking.
- Persistent volumes.
- Environment configuration.
- Health checks.
- Startup dependencies.

Use Docker DNS names for service communication.

Do not use localhost for communication between containers.

Create:

- .dockerignore
- .gitignore
- .env.example

Never commit the actual .env file or credentials.

Support:

docker compose config

docker compose build

docker compose up -d

docker compose ps

docker compose logs

Verify that all images actually build and all required containers start successfully.

---

# 19. DATABASE MIGRATIONS

Create a PostgreSQL initialization script for all eight service databases.

Each service must maintain independent Alembic migrations.

Verify:

- UUID types.
- PostgreSQL ENUM types.
- Unique constraints.
- Local foreign keys.
- Appropriate indexes.
- Timezone-aware timestamps.
- Transaction behavior.
- Migration revision history.

Run real PostgreSQL migrations using:

alembic upgrade head

Do not use SQLite as a substitute for PostgreSQL migration verification.

Do not delete existing database volumes or production data.

---

# 20. PROJECT DIRECTORY STRUCTURE

Gym-allocation/
    database/
        init/
            create-databases.sql
    docs/
    frontend/
        src/
            components/
            pages/
            stores/
            hooks/
            lib/
            types/
            styles/
    gateway/
        api-gateway/
    infrastructure/
    services/
        identity-service/
        student-service/
        slot-service/
        allocation-service/
        attendance-service/
        notification-service/
        complaint-service/
        report-service/
    workers/
        background-worker/
    tests/
        integration/
        e2e/
        load/
    .dockerignore
    .gitignore
    .env.example
    docker-compose.yml
    README.md
    REQUIREMENTS.md
    system-architecture.md
    03-database.md

Each backend service should follow a consistent structure:

    app/
        main.py
        config.py
        database.py
        models/
        schemas/
        repositories/
        services/
        api/
        exceptions/
        clients/
    migrations/
    tests/
    Dockerfile
    requirements.txt
    alembic.ini
    .env.example
    README.md

Adapt the structure to existing repository conventions rather than creating duplicate implementations.

---

# 21. SECURITY REQUIREMENTS

Implement:

- Google OAuth authentication.
- JWT validation.
- RBAC.
- Secure session revocation.
- Server-side input validation.
- SQL injection prevention.
- CSRF protection where applicable.
- XSS prevention.
- Rate limiting.
- QR token replay prevention.
- Student data access restrictions.
- Secure secret management.
- Restricted CORS.
- Audit logging.
- HTTPS in production.
- Secure file upload validation.
- Least-privilege database permissions.
- Service-to-service authentication.

Never expose:

- Database credentials.
- JWT signing secrets.
- OAuth client secrets.
- Refresh tokens.
- Sensitive student information.

Do not log sensitive tokens or personal data unnecessarily.

---

# 22. TESTING REQUIREMENTS

## Unit Tests

Test business logic independently.

## API Tests

Test endpoints, validation, authentication, authorization, and error responses.

## PostgreSQL Integration Tests

Verify:

- Real migrations.
- Database constraints.
- Transactions.
- Row-level locking.
- Concurrent allocation.
- Atomic waitlist promotion.
- Duplicate attendance prevention.

## End-to-End Tests

Test the complete student workflow:

Google login → Student profile → Slot browsing → FCFS booking → QR pass → Trainer scan → Attendance → Points calculation → Membership evaluation.

Also test:

- Slot cancellation.
- Waitlist promotion.
- Membership revocation.
- Appeals.
- Approved exemptions.
- Complaint resolution.
- Report generation.
- Notification delivery.

## Concurrency Tests

Simulate:

- 100 simultaneous booking requests.
- 500 simultaneous booking requests.
- 1,000 simultaneous booking requests, if infrastructure permits.
- Multiple students requesting the final available seat.
- Concurrent cancellations.
- Concurrent waitlist promotions.
- Duplicate QR scans.
- Duplicate point transactions.

Measure:

- Successful requests.
- Failed requests.
- Average response time.
- P95 latency.
- Throughput.
- Database contention.
- Overbooking count.
- FCFS ordering violations.

Do not fabricate performance numbers.

Overbooking count must remain zero.

---

# 23. OBSERVABILITY

Implement:

- Structured application logs.
- Request correlation IDs.
- Service health endpoints.
- Readiness checks.
- Error tracking.
- API latency metrics.
- Database connection monitoring.
- Background job failure monitoring.

Prometheus and Grafana may be introduced as a later observability enhancement.

Do not add unnecessary infrastructure before the core system is working.

---

# 24. DEVELOPMENT ROADMAP

Complete the project in controlled phases.

Phase 0 — Repository inspection and architecture planning.

Phase 1 — PostgreSQL, Redis, Docker and database infrastructure.

Phase 2 — Identity Service.

Phase 3 — Student Service.

Phase 4 — Slot Service.

Phase 5 — Allocation Service and FCFS concurrency protection.

Phase 6 — Attendance Service and QR verification.

Phase 7 — Points engine and membership retention.

Phase 8 — Notification Service.

Phase 9 — Complaint Service.

Phase 10 — Report Service.

Phase 11 — API Gateway.

Phase 12 — Background workers.

Phase 13 — React frontend and all user dashboards.

Phase 14 — Real PostgreSQL and Docker integration.

Phase 15 — End-to-end testing, concurrency testing and security review.

Phase 16 — Deployment documentation and production readiness review.

For an existing repository, identify completed phases and skip verified work.

Do not assume that a feature is complete merely because its directory or Dockerfile exists.

---

# 25. EXECUTION RULES

Before implementation:

1. Inspect the repository.
2. Read all existing requirements and architecture documents.
3. Review Git status and recent commits.
4. Identify implemented, partially implemented and missing features.
5. Identify existing tests.
6. Identify security and architecture inconsistencies.
7. Produce a phased implementation plan.
8. Start with the first incomplete dependency.

During implementation:

- Do not rewrite working services unnecessarily.
- Do not introduce duplicate models or APIs.
- Do not change architecture without documenting the reason.
- Do not use placeholder implementations for critical functionality.
- Do not silently replace real APIs with mock data.
- Do not skip database migrations.
- Do not skip tests.
- Do not claim unexecuted tests passed.
- Do not commit secrets.
- Do not delete existing data.
- Do not push changes without explicit authorization.
- Stop destructive operations and request approval.
- Use bounded command timeouts.
- Investigate commands that stop producing output.
- Do not repeatedly rerun already verified tests without a reason.

At the end of every phase:

- List files created.
- List files modified.
- Explain functionality implemented.
- Explain architectural decisions.
- Report actual test results.
- Identify known limitations.
- Identify remaining work.

Maintain docs/PROJECT-PROGRESS.md as the development progresses.

---

# 26. FINAL DELIVERABLES

Deliver:

1. Complete React frontend.
2. Eight functional backend microservices.
3. Eight service-owned PostgreSQL databases.
4. Redis infrastructure.
5. Dockerfiles.
6. Docker Compose configuration.
7. API Gateway.
8. Background workers.
9. Google OAuth authentication.
10. FCFS allocation and waiting-list system.
11. Secure QR attendance system.
12. Points-based membership retention system.
13. Notification system.
14. Complaint management.
15. Administrative reports.
16. Alembic migrations.
17. Automated tests.
18. PostgreSQL concurrency test results.
19. API documentation.
20. Architecture documentation.
21. Deployment instructions.
22. Security verification report.
23. Production integration report.

---

# 27. DEFINITION OF DONE

The application is considered complete only when:

- All required Docker images build.
- All required containers start successfully.
- PostgreSQL and Redis are healthy.
- All eight database migrations execute successfully.
- All backend services communicate through real REST APIs.
- Authentication and authorization work.
- Students can reserve slots using FCFS.
- Concurrent requests cannot cause overbooking.
- QR passes are securely generated and verified.
- Attendance is recorded correctly.
- Points are calculated without duplicate transactions.
- Membership evaluations follow configurable policies.
- Approved revocations release capacity.
- New applicants receive vacant slots through FCFS.
- Notifications are delivered through configured channels.
- Admins can manage the entire gym operation.
- Reports contain real operational data.
- Frontend pages use actual backend APIs.
- Automated and integration tests pass.
- Remaining limitations are explicitly documented.

FINAL INSTRUCTION:

Build GymSlot as a reliable university gym management platform, not merely a collection of microservices.

Prioritize business correctness, security, fairness, maintainability, and actual working functionality over unnecessary technical complexity.

Begin by inspecting the repository and generating a detailed implementation plan. Then execute the plan phase by phase, verify each milestone, and continue until all feasible requirements are implemented.

Do not fabricate completion status. If a task is blocked by missing credentials, infrastructure, permissions, or external dependencies, document the blocker clearly and continue with independent tasks.