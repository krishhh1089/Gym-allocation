# API guide

The browser prefix is /api. Interactive FastAPI contracts are exposed on each local service at /docs and /openapi.json. Example [allocation schema](http://localhost:18004/docs). Internal paths require service credentials and cannot be routed via the gateway. Send browser Origin and the HttpOnly cookies returned by login. Errors use detail, with validation failures represented by arrays. All body payloads are JSON unless OpenAPI specifies query parameters.

|Local port|Owner|Main paths|
|---|---|---|
|18001|Identity|/auth/login, /auth/callback, /auth/me, /auth/refresh, /auth/logout, /users|
|18002|Student|/students, /students/me, /students/import, /students/photo|
|18003|Slot|/gyms, /slots|
|18004|Allocation|/windows, /allocations, /reviews|
|18005|Attendance|/sessions, /attendance, /policy, /leave|
|18006|Notification|/notifications, /announcements, /templates|
|18007|Complaint|/complaints, /complaints/{id}/comments|
|18008|Report|/reports, /reports/{id}?excel=true|

## Core workflow

1. GET /windows as student. POST /allocations?window={uuid} with a fresh UUID in Idempotency-Key. Reuse that key for retries. GET /allocations for position. POST /allocations/{id}/cancel or /allocations/{id}/transfer?window={uuid}.
2. POST /allocations/{id}/pass returns a one-use token valid for 60 seconds. POST /sessions/{id}/open as assigned trainer, then POST /sessions/{id}/scan with token, or registration and reason. GET /sessions/{id}/roster. POST /sessions/{id}/close after scheduled end.
3. GET /attendance for records, leave and ledger. Admin POST /attendance/{id}/correct?event=PRESENT&reason=... after finalization. POST /reviews/evaluate triggers evaluation. POST /reviews/{id}/appeal?reason=... and POST /reviews/{id}/decision?retain=true&reason=... implement review.
4. POST /reports with kind and optional filters. Poll GET /reports for READY. Download by ID using the same administrative session. Audit reports require SUPER_ADMIN.
