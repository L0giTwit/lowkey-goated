# AWS Services Integration & Account Prerequisites

## 1. Integrated AWS Services

| Service | Usage in SaathRide | Implementation Files |
| :--- | :--- | :--- |
| **Amazon Cognito** | University user authentication, STUDENT/STAFF/ADMIN groups, JWKS RS256 verification, PreSignUp domain allowlist trigger, PostConfirmation profile provisioning | `app/integrations/cognito.py`, `app/workers/cognito_triggers.py`, `infrastructure/lib/saathride-stack.ts` |
| **Amazon API Gateway** | HTTP API v2, Cognito JWT Authorizer on `/api/v1/{proxy+}`, CORS preflight | `infrastructure/lib/saathride-stack.ts` |
| **AWS Lambda** | FastAPI + Mangum API handler, Cognito triggers, SQS notification worker, Step Functions report worker | `app/main.py`, `app/workers/*.py` |
| **Amazon DynamoDB** | Single-table storage with 3 GSIs, ACID `TransactWriteItems`, optimistic concurrency, TTL | `app/integrations/dynamodb.py`, `app/repositories/*.py` |
| **Amazon Location Service** | `CalculateRoute` (road geometry/distance/time), `CalculateRouteMatrix` (inter-origin detour & walking accessibility to approved pickup points), `SearchPlaceIndexForText` | `app/integrations/location.py`, `app/services/routing_service.py` |
| **Amazon EventBridge Scheduler** | One-shot `at(...)` schedules in campus timezone at T-24h and T-2h, upsert on time update, delete on cancel, skip past reminders | `app/integrations/eventbridge.py` |
| **Amazon SQS** | Notification queue + DLQ, Report queue + DLQ, partial batch failure reporting | `app/integrations/sqs.py`, `app/workers/notification_worker.py` |
| **Amazon SES** | Transactional emails via `sesv2:SendEmail` for travel confirmations, join requests, pickup confirmation, departure reminders, report acknowledgements | `app/integrations/ses.py` |
| **AWS AppSync** | Real-time GraphQL subscriptions (`onBoardEvent`, `onGroupEvent`) with IAM SigV4 mutations and Cognito/DynamoDB subscription authorisation | `app/integrations/appsync.py`, `graphql/schema.graphql`, `graphql/resolvers/*.js` |
| **AWS Step Functions** | Safety report review workflow (`AcknowledgeReporter` -> `WaitForAdminReview` via `.waitForTaskToken` -> `CloseWorkflow`) | `app/integrations/stepfunctions.py`, `state-machines/report_workflow.asl.json` |
| **Amazon CloudWatch** | Structured JSON logging via Powertools, log retention policies, alarms on API errors and SQS DLQ depth | `app/utils/logging.py`, `infrastructure/lib/saathride-stack.ts` |

## 2. Manual Account-Level Configuration Required Before Production Use

1. **Amazon SES Production Access & Identity Verification:**
   - Verify the sender email address (`SES_SENDER_EMAIL`) or university sending domain (DKIM/SPF) in the target AWS region's SES console.
   - New AWS accounts start in **SES Sandbox Mode** (can only send to verified recipient addresses, max 200 emails/24h). Request **SES Production Access** in AWS Console before onboarding campus users.
2. **Amazon Location Service Data Provider:**
   - CDK provisions `CfnRouteCalculator` and `CfnPlaceIndex` using `Esri` (default) or `Here`. Ensure your AWS account accepts Amazon Location Service data provider terms in the deployment region (`ap-south-1` or your chosen region) and verify service availability before deploying.
3. **Lambda Python Dependency Packaging:**
   - Before running `cdk deploy`, install Python runtime dependencies (`pip install -r requirements.txt -t ...` or enable CDK Python bundling / Lambda Layer) so the deployed Lambda asset includes `fastapi`, `mangum`, `pydantic`, `aws-lambda-powertools`, and `PyJWT`.
4. **University Roster / Admin Approval:**
   - Set `REQUIRE_ADMIN_APPROVAL=true` in production and seed initial `ADMIN` users in Cognito's `ADMIN` group so verified email alone cannot grant access without institutional approval when required.
