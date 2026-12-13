# SaathRide Security & Privacy Architecture

## 1. Authentication & Campus Verification
- **Amazon Cognito JWT Verification:** Production requests require valid `RS256` Cognito ID or Access tokens verified against the User Pool JWKS endpoint, checking `iss`, `token_use`, `client_id`/`aud`, and `exp`.
- **University Domain Allowlist:** Both Cognito `PreSignUp` trigger and backend provisioning enforce `ALLOWED_UNIVERSITY_DOMAINS`.
- **Institutional Approval Gate:** `REQUIRE_ADMIN_APPROVAL=true` places newly email-verified accounts into `PENDING_ADMIN_APPROVAL` until an authorised campus `ADMIN` verifies them via `POST /api/v1/admin/users/{user_id}/verify` (or an approved roster).
- **Suspended & Unverified Rejection:** `get_verified_user` rejects `PENDING_EMAIL`, `PENDING_ADMIN_APPROVAL`, and `SUSPENDED` accounts on all core platform endpoints.
- **No Passwords in DynamoDB:** Passwords live strictly inside Amazon Cognito.

## 2. Authorisation & Isolation
- **Role-Based Access Control (RBAC):** Roles `STUDENT`, `STAFF`, and `ADMIN` are enforced via FastAPI dependencies and Cognito User Pool groups.
- **University-Level Data Isolation:** Travel posts, term-break boards, route matches, pickup points, groups, trips, and reports are scoped to the user's `university_id`.
- **Ownership & Membership Enforcement:** Only post creators can edit/cancel posts; only group organisers can accept/reject join requests or finalise pickup confirmation; only active group members can vote on pickup proposals or view group member rosters.

## 3. Location & Report Privacy
- **No Residential Addresses Exposed:** Term-break board summaries coarsen origin coordinates to 3 decimal places (~110m) and omit `creator_id`. Custom pickup proposals reject private residential keywords (`flat no`, `apartment`, `house no`, etc.) and recommend admin-approved public locations.
- **No Continuous GPS Tracking:** Only coarse origin area coordinates and trip departure/completion confirmations are stored.
- **Confidential Reporting:** Safety reports are visible only to the reporter (`GET /api/v1/reports/my`, without internal `admin_notes` or `task_token`) and authorised university administrators (`GET /api/v1/admin/reports`). Reports are never published to AppSync subscriptions and never auto-penalise users without administrative review.

## 4. Operational Protections
- **Idempotency:** Mutating endpoints accept `Idempotency-Key` backed by conditional DynamoDB writes (`IDEMPOTENCY_RECORD` with 24h TTL).
- **Rate Limiting & Security Headers:** Per-client sliding-window rate limiting + API Gateway stage throttling + `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store`.
- **Log Sanitization:** `sanitize_log_payload` masks email local-parts, strips JWTs/Authorization headers, and rounds coordinates in logs.
- **Audit Logging:** All admin verifications, suspensions, and report status updates write immutable `AUDIT_LOG` records in DynamoDB.
