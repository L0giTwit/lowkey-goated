"""Shared DynamoDB conversion, serialization, and conditional transaction helpers."""

from decimal import Decimal
from enum import Enum
from typing import Any

import boto3
from boto3.dynamodb.types import TypeDeserializer, TypeSerializer

_serializer = TypeSerializer()
_deserializer = TypeDeserializer()


def to_dynamo_value(val: Any) -> Any:
    """Recursively convert floats to Decimal and Enums to strings for DynamoDB storage."""
    if isinstance(val, Enum):
        return val.value
    if isinstance(val, float):
        return Decimal(str(val))
    if isinstance(val, dict):
        return {k: to_dynamo_value(v) for k, v in val.items() if v is not None}
    if isinstance(val, list):
        return [to_dynamo_value(v) for v in val]
    return val


def low_level_client_from_table(table: Any) -> Any:
    """Return a clean low-level DynamoDB client or SQLClientAdapter."""
    meta_client = table.meta.client
    # SQLClientAdapter does not have botocore's _service_model attribute
    if not hasattr(meta_client, "_service_model"):
        return meta_client
    region = getattr(meta_client.meta, "region_name", "ap-south-1")
    endpoint_url = getattr(getattr(meta_client, "_endpoint", None), "host", None)
    # Only pass endpoint_url when pointing at a non-AWS endpoint (e.g. DynamoDB Local)
    kwargs: dict[str, Any] = {"region_name": region}
    if endpoint_url and "amazonaws.com" not in str(endpoint_url):
        kwargs["endpoint_url"] = endpoint_url
    return boto3.client("dynamodb", **kwargs)


def from_dynamo_value(val: Any) -> Any:
    """Recursively convert Decimal back to int/float after DynamoDB reads."""
    if isinstance(val, Decimal):
        if val % 1 == 0:
            return int(val)
        return float(val)
    if isinstance(val, dict):
        return {k: from_dynamo_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [from_dynamo_value(v) for v in val]
    return val


def serialize_item(item: dict[str, Any]) -> dict[str, Any]:
    """Serialize Python dict to low-level DynamoDB AttributeValue map (for TransactWriteItems)."""
    clean = to_dynamo_value(item)
    return {k: _serializer.serialize(v) for k, v in clean.items()}


def serialize_value(val: Any) -> dict[str, Any]:
    """Serialize a single Python value to DynamoDB AttributeValue."""
    return _serializer.serialize(to_dynamo_value(val))
