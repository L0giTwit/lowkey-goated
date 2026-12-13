"""Amazon DynamoDB client, resource, and table schema bootstrap."""

from typing import Any

import boto3
from botocore.exceptions import ClientError

from app.config import Settings, get_settings
from app.utils.logging import logger


def get_dynamodb_resource(settings: Settings | None = None) -> Any:
    cfg = settings or get_settings()
    kwargs: dict[str, Any] = {"region_name": cfg.aws_region}
    if cfg.dynamodb_endpoint_url:
        kwargs["endpoint_url"] = cfg.dynamodb_endpoint_url
        if cfg.environment in ("local", "test"):
            kwargs.setdefault("aws_access_key_id", "local")
            kwargs.setdefault("aws_secret_access_key", "local")
    return boto3.resource("dynamodb", **kwargs)


def get_dynamodb_client(settings: Settings | None = None) -> Any:
    cfg = settings or get_settings()
    kwargs: dict[str, Any] = {"region_name": cfg.aws_region}
    if cfg.dynamodb_endpoint_url:
        kwargs["endpoint_url"] = cfg.dynamodb_endpoint_url
        if cfg.environment in ("local", "test"):
            kwargs.setdefault("aws_access_key_id", "local")
            kwargs.setdefault("aws_secret_access_key", "local")
    return boto3.client("dynamodb", **kwargs)


def get_table(settings: Settings | None = None) -> Any:
    cfg = settings or get_settings()
    if cfg.storage_backend == "sql":
        from app.integrations.sql_store import SQLTableAdapter

        return SQLTableAdapter(cfg.database_url, table_name=cfg.dynamodb_table_name)
    return get_dynamodb_resource(cfg).Table(cfg.dynamodb_table_name)


def ensure_saathride_table(settings: Settings | None = None) -> Any:
    """Create the single-table DynamoDB schema if it does not already exist (for local/test)."""
    cfg = settings or get_settings()
    client = get_dynamodb_client(cfg)
    table_name = cfg.dynamodb_table_name

    try:
        client.describe_table(TableName=table_name)
        return get_table(cfg)
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    logger.info("Creating DynamoDB table", extra={"table_name": table_name})
    client.create_table(
        TableName=table_name,
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
            {"AttributeName": "GSI1PK", "AttributeType": "S"},
            {"AttributeName": "GSI1SK", "AttributeType": "S"},
            {"AttributeName": "GSI2PK", "AttributeType": "S"},
            {"AttributeName": "GSI2SK", "AttributeType": "S"},
            {"AttributeName": "GSI3PK", "AttributeType": "S"},
            {"AttributeName": "GSI3SK", "AttributeType": "S"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "GSI1",
                "KeySchema": [
                    {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
            {
                "IndexName": "GSI2",
                "KeySchema": [
                    {"AttributeName": "GSI2PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI2SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
            {
                "IndexName": "GSI3",
                "KeySchema": [
                    {"AttributeName": "GSI3PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI3SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
        ],
        BillingMode="PAY_PER_REQUEST",
    )

    waiter = client.get_waiter("table_exists")
    waiter.wait(TableName=table_name)

    try:
        client.update_time_to_live(
            TableName=table_name,
            TimeToLiveSpecification={"Enabled": True, "AttributeName": "ttl"},
        )
    except ClientError as exc:
        logger.warning("Failed to enable TTL on DynamoDB table", extra={"error": str(exc)})

    return get_table(cfg)
