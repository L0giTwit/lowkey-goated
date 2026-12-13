# SaathRide Backend Architecture

**Tagline:** Same route. Shared journey.  
**Track:** AWS CodeQuest — Track 3: Shared Ride (University-Only Coordination Platform)

## 1. Architectural Principles

SaathRide is a **ride coordination platform** for verified university students, staff, and faculty travelling during term breaks. It intentionally excludes commercial cab booking, online payments, wallets, driver accounts, vehicle fleets, and continuous GPS tracking.

1. **Modular Serverless Monolith (FastAPI + Mangum):** A single FastAPI application packaged for AWS Lambda avoids microservice sprawl while preserving clean domain boundaries (`api -> services -> repositories -> integrations`).
2. **Separate Event-Driven Workers:** Cognito triggers, SQS/SES notification delivery, and Step Functions report review tasks run in isolated Lambda handlers with least-privilege IAM roles.
3. **Zero Table Scans:** Every operational DynamoDB query targets a primary key or Global Secondary Index (`GSI1`, `GSI2`, `GSI3`).
4. **Atomic Concurrency Control:** Group creation, join request acceptance, group leave/cancel, and trip record creation execute inside DynamoDB `TransactWriteItems` or optimistic versioned conditional writes.
5. **Strict Mock Isolation:** Mock authentication, mock routing, and mock AWS integrations are blocked at startup by Pydantic validation whenever `ENVIRONMENT` is not `local` or `test`.

## 2. Logical Request & Event Flows

```text
Client Application
   │ HTTPS + Cognito JWT
   ▼
Amazon API Gateway (HTTP API + Cognito JWT Authorizer)
   │
   ▼
AWS Lambda (FastAPI + Mangum)
   ├──► Amazon DynamoDB (Single-Table + GSI1/GSI2/GSI3 + Transactions)
   ├──► Amazon Location Service (CalculateRoute + CalculateRouteMatrix)
   ├──► AWS AppSync (SigV4 IAM Mutations -> Cognito-Authorised Subscriptions)
   ├──► Amazon EventBridge Scheduler (24h & 2h Departure Reminders)
   ├──► Amazon SQS (Notification Queue + Report Queue + DLQs)
   └──► AWS Step Functions (Report Review State Machine)
```

### Asynchronous Notification Flow
1. Business operation persists an outbox record (`NOTIFICATION_OUTBOX`) and enqueues an event onto `NotificationQueue` (or EventBridge Scheduler triggers at `T-24h` / `T-2h`).
2. `NotificationWorkerFn` consumes the SQS batch with `reportBatchItemFailures: true`.
3. Worker acquires a DynamoDB `IDEMPOTENCY_RECORD` with TTL so duplicate deliveries never send duplicate emails.
4. Worker sends the email via Amazon SES (`sesv2:SendEmail`) and updates the outbox status. Failures retry up to 3 times before routing to `NotificationDLQ` with a CloudWatch Alarm.

### Real-Time Updates Flow
1. Business operation persists state in DynamoDB.
2. Backend signs an IAM SigV4 GraphQL mutation (`publishBoardEvent` or `publishGroupEvent`) against AWS AppSync.
3. AppSync enforces Cognito User Pool claims on `onBoardEvent` (same `university_id`) and DynamoDB group membership lookup on `onGroupEvent` (active `MEMBER#{sub}`).
4. Safety reports are excluded from the GraphQL schema entirely.

### Safety Report Workflow
1. User submits a report (`POST /api/v1/reports`) -> persisted in DynamoDB (`OPEN`) -> event sent to `ReportQueue` and Step Functions execution started.
2. `AcknowledgeReporter` marks the report `ACKNOWLEDGED` and sends a private acknowledgement email to the reporter.
3. `WaitForAdminReview` invokes `NOTIFY_ADMIN` with `.waitForTaskToken`, saves the task token privately on the report record, moves status to `UNDER_REVIEW`, and alerts campus administrators.
4. Administrator reviews and resolves/dismisses via `PATCH /api/v1/admin/reports/{report_id}`, which calls `states:SendTaskSuccess` and records an immutable audit log entry.
5. `CloseWorkflow` finalises the Step Functions execution.
