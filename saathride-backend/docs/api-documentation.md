# SaathRide REST & GraphQL API Documentation

Interactive Swagger UI is served at `GET /docs` and OpenAPI JSON at `GET /openapi.json`.  
All `/api/v1/*` endpoints require `Authorization: Bearer <Cognito-JWT>`.

## 1. REST Endpoints Summary

### Health
- `GET /health` — Service health, storage backend, and auth mode metadata.

### Authentication (when `AUTH_MODE=builtin`, e.g. Render)
- `POST /api/v1/auth/register` — Register a university student or staff member (domain allowlist enforced, PBKDF2 password hashing, returns Bearer JWT).
- `POST /api/v1/auth/login` — Authenticate with university email + password and receive Bearer JWT.

### Users
- `GET /api/v1/users/me` — Authenticated user profile & verification status.
- `PATCH /api/v1/users/me` — Update `full_name` or `campus_affiliation`.

### Travel Posts
- `POST /api/v1/travel-posts` — Create (and optionally publish) a travel post (`RAILWAY_STATION` or `AIRPORT`). Supports `Idempotency-Key`.
- `GET /api/v1/travel-posts` — Paginated list of caller's travel posts.
- `GET /api/v1/travel-posts/{post_id}` — Retrieve travel post details (university-isolated).
- `PATCH /api/v1/travel-posts/{post_id}` — Edit own travel post (subject to group-state guards).
- `DELETE /api/v1/travel-posts/{post_id}` — Cancel own travel post.

### Term-Break Travel Board
- `GET /api/v1/term-break-board` — Grouped travel board by destination, date, time bucket, and departure window.
  - Query params: `destination`, `destination_type`, `departure_date`, `departure_window`, `university_id`, `compatible_with_post_id`, `page`, `limit`.

### Intelligent Route Matching
- `POST /api/v1/matches/search` — Search compatible co-travellers by `post_id` or ad-hoc route parameters.
- `GET /api/v1/travel-posts/{post_id}/matches` — Ranked compatible matches with score breakdown and suggested public pickup points.

### Shared Ride Groups & Join Requests
- `POST /api/v1/groups` — Form a passenger group from a published travel post (atomic DynamoDB transaction).
- `GET /api/v1/groups/my` — List caller's groups.
- `GET /api/v1/groups/{group_id}` — Group details.
- `GET /api/v1/groups/{group_id}/members` — Group member roster (members/admin only).
- `POST /api/v1/groups/{group_id}/join` — Request membership in a group.
- `POST /api/v1/groups/{group_id}/leave` — Leave a group (releases travel post).
- `POST /api/v1/groups/{group_id}/cancel` — Cancel group (organiser/admin) and cancel scheduled reminders.
- `GET /api/v1/join-requests/my` — Caller's submitted join requests.
- `GET /api/v1/groups/{group_id}/requests` — Pending/historical join requests for a group (organiser/admin).
- `POST /api/v1/join-requests/{request_id}/accept` — Organiser accepts join request (atomic capacity & duplicate-membership check).
- `POST /api/v1/join-requests/{request_id}/reject` — Organiser rejects join request.

### Pickup Point Confirmation
- `GET /api/v1/pickup-points` — List admin-approved campus/public pickup points.
- `POST /api/v1/groups/{group_id}/pickup-proposals` — Propose an approved or validated public pickup point.
- `GET /api/v1/groups/{group_id}/pickup-proposals` — List pickup proposals and vote status.
- `POST /api/v1/groups/{group_id}/pickup-proposals/{proposal_id}/vote` — Vote `APPROVE` or `REJECT` (optimistic locking).
- `POST /api/v1/groups/{group_id}/confirm-pickup` — Organiser finalises approved pickup, confirms group, creates trip record, schedules 24h/2h reminders.

### Digital Trip Records
- `GET /api/v1/trips/my` — Caller's trip history.
- `GET /api/v1/trips/{trip_id}` — Trip details (participants/admin only).
- `POST /api/v1/trips/{trip_id}/confirm-departure` — Mark departure confirmed.
- `POST /api/v1/trips/{trip_id}/complete` — Mark shared trip completed.
- `POST /api/v1/trips/{trip_id}/cancel` — Cancel scheduled/confirmed trip before departure.

### Safety Reporting
- `POST /api/v1/reports` — Submit a confidential safety/misconduct report (starts Step Functions review workflow).
- `GET /api/v1/reports/my` — Caller's own report history.

### Administration (ADMIN role only)
- `GET /api/v1/admin/dashboard` — University metrics overview.
- `GET /api/v1/admin/users` — List university users with role/status filters.
- `POST /api/v1/admin/users/{user_id}/verify` — Approve/verify campus user.
- `POST /api/v1/admin/users/{user_id}/suspend` — Suspend account (syncs Cognito disable + audit log).
- `GET /api/v1/admin/reports` — View university reports.
- `GET /api/v1/admin/reports/{report_id}` — Full report details.
- `PATCH /api/v1/admin/reports/{report_id}` — Update status/notes/resolution (completes Step Functions task token if pending).
- `POST /api/v1/admin/pickup-points` — Add approved public pickup point.
- `PATCH /api/v1/admin/pickup-points/{point_id}` — Update/deactivate approved pickup point.

## 2. AppSync GraphQL Subscriptions (`graphql/schema.graphql`)
- `onBoardEvent(universityId: ID!)` — Real-time travel post/board updates (Cognito `custom:university_id` verified).
- `onGroupEvent(groupId: ID!)` — Real-time membership, pickup proposal/vote, and group status updates (verified against DynamoDB `MEMBER#{sub}`).
