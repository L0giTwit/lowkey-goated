# SaathRide DynamoDB Database Architecture

## 1. Single-Table Design Rationale

SaathRide uses a **single-table DynamoDB design** (`saathride-{env}`) with `PK`, `SK`, and three Global Secondary Indexes (`GSI1`, `GSI2`, `GSI3`), plus a `ttl` attribute.

Why single-table over multi-table:
- **Atomic Cross-Entity Transactions:** Creating a ride group must atomically insert the group metadata, add the organiser membership item, and transition the travel post to `GROUPED` with an `active_group_id` guard. Accepting a join request must atomically update the request, add the member, increment `member_count` under `member_count < preferred_group_size`, and bind the requester's travel post. Single-table `TransactWriteItems` provides ACID guarantees across all of these items in one round-trip.
- **Predictable Performance & Zero Scans:** All 10 required query patterns execute as O(matching items) `GetItem` or `Query` calls.
- **Cost & Operational Simplicity:** One table with `PAY_PER_REQUEST` billing, unified point-in-time recovery, and a single TTL policy.

## 2. Key Schema & Indexes

| Attribute | Key Type | Purpose |
| :--- | :--- | :--- |
| `PK` | Table Partition Key | Primary entity identifier |
| `SK` | Table Sort Key | Sub-entity / metadata / membership / proposal |
| `GSI1PK` / `GSI1SK` | GSI1 | User-scoped queries, university user roster, group lookup |
| `GSI2PK` / `GSI2SK` | GSI2 | Term-break board (`destination_type + date`), email lookup, join request by ID, admin university reports, outbox status |
| `GSI3PK` / `GSI3SK` | GSI3 | Exact route-matching candidate lookup (`univ + destination_id + date`), platform-wide admin reports |
| `ttl` | TTL Attribute | Automatic expiry for `IDEMPOTENCY_RECORD` and `NOTIFICATION_OUTBOX` |

## 3. Entity Mapping & Access Patterns

| Entity | PK | SK | GSI1 | GSI2 | GSI3 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **USERS** | `USER#{user_id}` | `PROFILE` | `UNIV#{univ_id}#USERS` / `ROLE#{role}#USER#{user_id}` | `EMAIL#{email}` / `PROFILE` | — |
| **TRAVEL_POSTS** | `POST#{post_id}` | `METADATA` | `USER#{creator_id}#POSTS` / `DATE#{date}#POST#{post_id}` | `UNIV#{univ_id}#BOARD#{dest_type}#{date}` / `TIME#{start}#DEST#{dest_id}#POST#{post_id}` | `UNIV#{univ_id}#DEST#{dest_id}#DATE#{date}` / `TIME#{start}#POST#{post_id}` |
| **RIDE_GROUPS** | `GROUP#{group_id}` | `METADATA` | `UNIV#{univ_id}#GROUPS` / `DATE#{date}#STATUS#{status}#GROUP#{group_id}` | `UNIV#{univ_id}#DEST#{dest_id}#DATE#{date}#GROUPS` / `TIME#{start}#GROUP#{group_id}` | — |
| **GROUP_MEMBERSHIPS** | `GROUP#{group_id}` | `MEMBER#{user_id}` | `USER#{user_id}#GROUPS` / `GROUP#{group_id}` | — | — |
| **JOIN_REQUESTS** | `GROUP#{group_id}` | `JOINREQ#{req_id}` | `USER#{user_id}#JOINREQS` / `CREATED#{ts}#REQ#{req_id}` | `JOINREQ#{req_id}` / `METADATA` | — |
| **PICKUP_LOCATIONS** | `UNIV#{univ_id}#PICKUPS` | `POINT#{point_id}` | `PICKUP#{point_id}` / `METADATA` | — | — |
| **PICKUP_PROPOSALS** | `GROUP#{group_id}` | `PICKUP_PROP#{prop_id}` | — | — | — |
| **TRIP_RECORDS** | `TRIP#{trip_id}` | `METADATA` | `GROUP#{group_id}#TRIP` / `TRIP#{trip_id}` | `UNIV#{univ_id}#TRIPS` / `STATUS#{status}#DEP#{dep}#{trip_id}` | — |
| **USER_TRIP_INDEX** | `USER#{user_id}` | `TRIP#{dep}#{trip_id}` | — | — | — |
| **REPORTS** | `REPORT#{report_id}` | `METADATA` | `USER#{reporter_id}#REPORTS` / `SUBMITTED#{ts}#REPORT#{report_id}` | `UNIV#{univ_id}#REPORTS` / `STATUS#{status}#SUBMITTED#{ts}#REPORT#{report_id}` | `ADMIN_REPORTS` / `STATUS#{status}#SUBMITTED#{ts}#REPORT#{report_id}` |
| **NOTIFICATION_OUTBOX** | `NOTIF#{notif_id}` | `METADATA` | `GROUP#{group_id}#NOTIFS` / `CREATED#{ts}#NOTIF#{notif_id}` | `NOTIF_STATUS#{status}` / `CREATED#{ts}#NOTIF#{notif_id}` | — |
| **IDEMPOTENCY_RECORDS** | `IDEMP#{scope}#{key}` | `RECORD` | — | — | — |
| **AUDIT_LOGS** | `AUDIT#{univ_id}#{date}` | `TS#{ts}#ID#{audit_id}` | `AUDIT_ACTOR#{actor_id}` / `TS#{ts}#ID#{audit_id}` | — | — |
