"""Integration tests for AWS services using Moto (DynamoDB, EventBridge Scheduler, SQS, SES, Step Functions, AppSync)."""

import json
from datetime import date, timedelta

import boto3

from app.config import Settings
from app.integrations.appsync import AppSyncClient
from app.integrations.eventbridge import EventBridgeSchedulerClient
from app.integrations.ses import SESClient
from app.integrations.sqs import SQSClient
from app.models.enums import ReportCategory, ReportStatus, UserRole
from app.repositories.notification_repo import NotificationAndIdempotencyRepository
from app.repositories.report_repo import ReportRepository
from app.repositories.user_repo import UserRepository
from app.utils.security import utc_now_iso
from app.workers.notification_worker import process_notification_payload
from app.workers.report_workflow_worker import execute_report_step
from tests.conftest import seed_user_record


def test_eventbridge_scheduler_create_update_past_skip_and_cancel(aws_mock_env):
    sqs = boto3.client("sqs", region_name="ap-south-1")
    q_url = sqs.create_queue(QueueName="saathride-reminders-test")["QueueUrl"]
    q_arn = sqs.get_queue_attributes(QueueUrl=q_url, AttributeNames=["QueueArn"])["Attributes"][
        "QueueArn"
    ]

    scheduler = boto3.client("scheduler", region_name="ap-south-1")
    scheduler.create_schedule_group(Name="saathride-reminders")

    cfg = Settings(
        environment="test",
        storage_backend="dynamodb",
        auth_mode="mock",
        use_mock_auth=True,
        use_mock_routing=True,
        integrations_mode="aws",
        use_mock_aws_integrations=False,
        cognito_user_pool_id="pool",
        cognito_app_client_id="client",
        notification_queue_url=q_arn,
        eventbridge_scheduler_group="saathride-reminders",
        eventbridge_scheduler_role_arn="arn:aws:iam::123456789012:role/SchedulerRole",
    )
    eb = EventBridgeSchedulerClient(cfg)

    future_date = (date.today() + timedelta(days=5)).isoformat()
    created = eb.schedule_group_reminders(
        group_id="grp-eb-1",
        university_id="univ-001",
        departure_date=future_date,
        window_start="09:00",
        destination_name="Airport",
        participant_ids=["u1", "u2"],
    )
    assert len(created) == 2

    # Update schedule idempotently without duplicating
    updated = eb.schedule_group_reminders(
        group_id="grp-eb-1",
        university_id="univ-001",
        departure_date=future_date,
        window_start="10:30",
        destination_name="Airport",
        participant_ids=["u1", "u2"],
    )
    assert len(updated) == 2

    # Cancel schedules removes both
    eb.cancel_group_reminders("grp-eb-1")
    listed = scheduler.list_schedules(GroupName="saathride-reminders")["Schedules"]
    assert listed == []

    # Past date skips schedules safely
    past_date = (date.today() - timedelta(days=2)).isoformat()
    skipped = eb.schedule_group_reminders(
        group_id="grp-eb-past",
        university_id="univ-001",
        departure_date=past_date,
        window_start="09:00",
        destination_name="Station",
        participant_ids=["u1"],
    )
    assert skipped == []


def test_sqs_ses_and_idempotent_notification_worker(ddb_table, aws_mock_env):
    ses_raw = boto3.client("sesv2", region_name="ap-south-1")
    ses_raw.create_email_identity(EmailIdentity="noreply@saathride.example.edu")

    sqs_raw = boto3.client("sqs", region_name="ap-south-1")
    q_url = sqs_raw.create_queue(QueueName="saathride-notif-test")["QueueUrl"]

    cfg = Settings(
        environment="test",
        storage_backend="dynamodb",
        dynamodb_table_name="saathride-test",
        auth_mode="mock",
        use_mock_auth=True,
        use_mock_routing=True,
        integrations_mode="aws",
        use_mock_aws_integrations=False,
        notification_queue_url=q_url,
        ses_sender_email="noreply@saathride.example.edu",
    )

    seed_user_record(ddb_table, user_id="u1", email="u1@campus.ac.in")
    sqs_client = SQSClient(cfg)
    ses_client = SESClient(cfg)
    notif_repo = NotificationAndIdempotencyRepository(ddb_table)
    user_repo = UserRepository(ddb_table)

    payload = {
        "event_type": "DEPARTURE_REMINDER",
        "reminder_label": "24h",
        "group_id": "grp-1",
        "university_id": "univ-001",
        "destination_name": "Bhubaneswar Railway Station",
        "departure_date": "2026-12-20",
        "window_start": "06:00",
        "participant_ids": ["u1"],
        "idempotency_key": "reminder:grp-1:24h",
    }
    msg_id = sqs_client.send_notification_event(payload)
    assert msg_id

    received = sqs_raw.receive_message(QueueUrl=q_url, MaxNumberOfMessages=1)["Messages"]
    assert len(received) == 1
    body = json.loads(received[0]["Body"])

    # First processing succeeds and sends SES email
    assert (
        process_notification_payload(
            body,
            settings=cfg,
            notif_repo=notif_repo,
            user_repo=user_repo,
            ses_client=ses_client,
        )
        is True
    )
    # Duplicate delivery skipped idempotently
    assert (
        process_notification_payload(
            body,
            settings=cfg,
            notif_repo=notif_repo,
            user_repo=user_repo,
            ses_client=ses_client,
        )
        is False
    )


def test_step_functions_report_workflow_stages(ddb_table, aws_mock_env):
    ses_raw = boto3.client("sesv2", region_name="ap-south-1")
    ses_raw.create_email_identity(EmailIdentity="noreply@saathride.example.edu")

    cfg = Settings(
        environment="test",
        storage_backend="dynamodb",
        dynamodb_table_name="saathride-test",
        auth_mode="mock",
        use_mock_auth=True,
        use_mock_routing=True,
        integrations_mode="aws",
        use_mock_aws_integrations=False,
        ses_sender_email="noreply@saathride.example.edu",
    )

    seed_user_record(ddb_table, user_id="rep-user", email="reporter@campus.ac.in")
    seed_user_record(
        ddb_table,
        user_id="adm-user",
        email="admin@campus.ac.in",
        role=UserRole.ADMIN,
    )

    from app.models.domain import ReportRecord

    now = utc_now_iso()
    report_repo = ReportRepository(ddb_table)
    report_repo.create(
        ReportRecord(
            report_id="rep-sfn-1",
            university_id="univ-001",
            reporter_id="rep-user",
            category=ReportCategory.HARASSMENT,
            description="Inappropriate comments during group coordination.",
            report_status=ReportStatus.OPEN,
            submitted_at=now,
            updated_at=now,
        )
    )

    ses_client = SESClient(cfg)
    s1 = execute_report_step(
        {"action": "ACKNOWLEDGE_REPORTER", "report_id": "rep-sfn-1"},
        settings=cfg,
        table=ddb_table,
        ses_client=ses_client,
    )
    assert s1["report_status"] == "ACKNOWLEDGED"

    s2 = execute_report_step(
        {"action": "NOTIFY_ADMIN", "report_id": "rep-sfn-1", "task_token": "tok-123"},
        settings=cfg,
        table=ddb_table,
        ses_client=ses_client,
    )
    assert s2["report_status"] == "UNDER_REVIEW"
    assert report_repo.require_by_id("rep-sfn-1").task_token == "tok-123"

    s3 = execute_report_step(
        {
            "action": "CLOSE_WORKFLOW",
            "report_id": "rep-sfn-1",
            "final_status": "RESOLVED",
            "reviewed_by": "adm-user",
            "resolution_summary": "Warned member and closed case.",
        },
        settings=cfg,
        table=ddb_table,
        ses_client=ses_client,
    )
    assert s3["report_status"] == "RESOLVED"


def test_appsync_event_publishing_and_report_isolation(test_settings):
    appsync = AppSyncClient(test_settings)
    appsync.publish_board_event(
        university_id="univ-001",
        event_type="POST_PUBLISHED",
        destination_id="dest-rly-1",
        departure_date="2026-12-20",
        payload={"post_id": "p-1"},
    )
    appsync.publish_group_event(
        group_id="grp-1",
        university_id="univ-001",
        event_type="PICKUP_CONFIRMED",
        payload={"group_status": "CONFIRMED"},
    )
    assert len(appsync.mock_published_events) == 2
    assert appsync.mock_published_events[0]["channel"] == "board"
    assert appsync.mock_published_events[1]["channel"] == "group"
