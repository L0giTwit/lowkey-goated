"""SQLAlchemy storage adapter supporting PostgreSQL (Render) and SQLite (local).

Implements the exact single-table DynamoDB interface (``get_item``, ``put_item``,
``query``, and ACID ``transact_write_items``) on top of an indexed relational
table so SaathRide runs natively on Render Free PostgreSQL or SQLite without
requiring AWS DynamoDB or Docker Compose.
"""

import json
import re
import time
from decimal import Decimal
from typing import Any

from boto3.dynamodb.types import TypeDeserializer
from botocore.exceptions import ClientError
from sqlalchemy import (
    BigInteger,
    Column,
    Index,
    MetaData,
    String,
    Table,
    Text,
    and_,
    create_engine,
    delete,
    or_,
    select,
)
from sqlalchemy.engine import Engine

from app.repositories.base import from_dynamo_value

_deserializer = TypeDeserializer()


def _normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        if obj % 1 == 0:
            return int(obj)
        return float(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def _to_plain(item: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(from_dynamo_value(item), default=_json_default))


def _deserialize_av_map(av_map: dict[str, Any]) -> dict[str, Any]:
    plain = {k: _deserializer.deserialize(v) for k, v in av_map.items()}
    return _to_plain(plain)


def _client_error(code: str, message: str, operation: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": message}}, operation)


def _eval_condition(
    expr: str | None,
    item: dict[str, Any] | None,
    names: dict[str, str] | None = None,
    values: dict[str, Any] | None = None,
) -> bool:
    """Evaluate DynamoDB ConditionExpression subsets safely against an item dict."""
    if not expr:
        return True
    names = names or {}
    values = values or {}

    def resolve_name(token: str) -> str:
        token = token.strip()
        return names.get(token, token)

    def resolve_val(token: str) -> Any:
        token = token.strip()
        if token in values:
            v = values[token]
            if isinstance(v, dict) and len(v) == 1 and next(iter(v)) in (
                "S",
                "N",
                "BOOL",
                "L",
                "M",
                "NULL",
            ):
                return from_dynamo_value(_deserializer.deserialize(v))
            return from_dynamo_value(v)
        return token

    def eval_atom(atom: str) -> bool:
        atom = atom.strip()
        if atom.startswith("(") and atom.endswith(")"):
            # Strip outer balanced parens
            depth = 0
            balanced = True
            for idx, ch in enumerate(atom):
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0 and idx < len(atom) - 1:
                        balanced = False
                        break
            if balanced:
                return eval_expr(atom[1:-1])

        m = re.fullmatch(r"attribute_not_exists\(([^)]+)\)", atom)
        if m:
            attr = resolve_name(m.group(1))
            return item is None or attr not in item or item[attr] is None

        m = re.fullmatch(r"attribute_exists\(([^)]+)\)", atom)
        if m:
            attr = resolve_name(m.group(1))
            return item is not None and attr in item and item[attr] is not None

        for op in ("<=", ">=", "<>", "=", "<", ">"):
            parts = _split_top_level(atom, f" {op} ")
            if len(parts) == 2:
                lhs_key = resolve_name(parts[0])
                rhs_raw = parts[1].strip()
                lhs_val = item.get(lhs_key) if item else None
                if rhs_raw.startswith(":"):
                    rhs_val = resolve_val(rhs_raw)
                else:
                    rhs_val = item.get(resolve_name(rhs_raw)) if item else None

                if lhs_val is None or rhs_val is None:
                    return False if op != "<>" else lhs_val != rhs_val
                if op == "=":
                    return lhs_val == rhs_val
                if op == "<>":
                    return lhs_val != rhs_val
                if op == "<":
                    return lhs_val < rhs_val
                if op == "<=":
                    return lhs_val <= rhs_val
                if op == ">":
                    return lhs_val > rhs_val
                if op == ">=":
                    return lhs_val >= rhs_val

        raise ValueError(f"Unsupported ConditionExpression atom: {atom}")

    def eval_expr(sub: str) -> bool:
        or_parts = _split_top_level(sub, " OR ")
        if len(or_parts) > 1:
            return any(eval_expr(p) for p in or_parts)
        and_parts = _split_top_level(sub, " AND ")
        if len(and_parts) > 1:
            return all(eval_expr(p) for p in and_parts)
        return eval_atom(sub)

    return eval_expr(expr)


def _split_top_level(text: str, sep: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    start = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and text[i : i + len(sep)].upper() == sep.upper():
            parts.append(text[start:i])
            start = i + len(sep)
            i = start
            continue
        i += 1
    parts.append(text[start:])
    return parts


def _apply_update_expression(
    item: dict[str, Any],
    expr: str,
    names: dict[str, str] | None = None,
    values: dict[str, Any] | None = None,
) -> dict[str, Any]:
    names = names or {}
    values = values or {}
    updated = dict(item)

    def resolve_name(tok: str) -> str:
        tok = tok.strip()
        return names.get(tok, tok)

    def resolve_val(tok: str) -> Any:
        tok = tok.strip()
        v = values[tok]
        if isinstance(v, dict) and len(v) == 1 and next(iter(v)) in (
            "S",
            "N",
            "BOOL",
            "L",
            "M",
            "NULL",
        ):
            return _to_plain({"x": _deserializer.deserialize(v)})["x"]
        return from_dynamo_value(v)

    # Split SET ... and optional REMOVE ...
    set_part = ""
    remove_part = ""
    upper = expr.upper()
    if " REMOVE " in upper:
        idx = upper.index(" REMOVE ")
        set_part = expr[:idx].strip()
        remove_part = expr[idx + len(" REMOVE ") :].strip()
    else:
        set_part = expr.strip()

    if set_part.upper().startswith("SET "):
        assignments = _split_top_level(set_part[4:], ",")
        for assign in assignments:
            lhs, rhs = assign.split("=", 1)
            attr = resolve_name(lhs)
            rhs = rhs.strip()
            m_append = re.fullmatch(r"list_append\(([^,]+),\s*([^)]+)\)", rhs)
            if m_append:
                existing = list(updated.get(resolve_name(m_append.group(1)), []))
                addition = list(resolve_val(m_append.group(2)))
                updated[attr] = existing + addition
            elif "+" in rhs:
                left_tok, right_tok = rhs.split("+", 1)
                base_val = updated.get(resolve_name(left_tok), 0)
                inc_val = resolve_val(right_tok)
                updated[attr] = base_val + inc_val
            else:
                updated[attr] = resolve_val(rhs)

    if remove_part:
        for rem in remove_part.split(","):
            updated.pop(resolve_name(rem), None)

    return updated


class SQLClientAdapter:
    """Provides boto3-compatible ``transact_write_items`` backed by SQLAlchemy ACID transactions."""

    def __init__(self, store: "SQLTableAdapter") -> None:
        self.store = store

    def transact_write_items(self, TransactItems: list[dict[str, Any]]) -> dict[str, Any]:
        with self.store.engine.begin() as conn:
            for entry in TransactItems:
                if "Put" in entry:
                    put = entry["Put"]
                    plain_item = _deserialize_av_map(put["Item"])
                    pk, sk = plain_item["PK"], plain_item["SK"]
                    existing = self.store._get_row_conn(conn, pk, sk)
                    if not _eval_condition(
                        put.get("ConditionExpression"),
                        existing,
                        put.get("ExpressionAttributeNames"),
                        put.get("ExpressionAttributeValues"),
                    ):
                        raise _client_error(
                            "TransactionCanceledException",
                            "Transaction condition failed on Put.",
                            "TransactWriteItems",
                        )
                    self.store._upsert_row_conn(conn, plain_item)

                elif "Update" in entry:
                    upd = entry["Update"]
                    key = _deserialize_av_map(upd["Key"])
                    existing = self.store._get_row_conn(conn, key["PK"], key["SK"])
                    if existing is None or not _eval_condition(
                        upd.get("ConditionExpression"),
                        existing,
                        upd.get("ExpressionAttributeNames"),
                        upd.get("ExpressionAttributeValues"),
                    ):
                        raise _client_error(
                            "TransactionCanceledException",
                            "Transaction condition failed on Update.",
                            "TransactWriteItems",
                        )
                    new_item = _apply_update_expression(
                        existing,
                        upd["UpdateExpression"],
                        upd.get("ExpressionAttributeNames"),
                        upd.get("ExpressionAttributeValues"),
                    )
                    self.store._upsert_row_conn(conn, new_item)

                elif "Delete" in entry:
                    dlt = entry["Delete"]
                    key = _deserialize_av_map(dlt["Key"])
                    existing = self.store._get_row_conn(conn, key["PK"], key["SK"])
                    if not _eval_condition(
                        dlt.get("ConditionExpression"),
                        existing,
                        dlt.get("ExpressionAttributeNames"),
                        dlt.get("ExpressionAttributeValues"),
                    ):
                        raise _client_error(
                            "TransactionCanceledException",
                            "Transaction condition failed on Delete.",
                            "TransactWriteItems",
                        )
                    self.store._delete_row_conn(conn, key["PK"], key["SK"])
        return {}


class _SQLTableMeta:
    def __init__(self, client: SQLClientAdapter) -> None:
        self.client = client


class SQLTableAdapter:
    """Single-table DynamoDB-compatible store backed by PostgreSQL or SQLite."""

    def __init__(self, database_url: str, table_name: str = "saathride") -> None:
        self.name = table_name
        normalized_url = _normalize_database_url(database_url)
        connect_args = {"check_same_thread": False} if normalized_url.startswith("sqlite") else {}
        self.engine: Engine = create_engine(
            normalized_url,
            future=True,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
        self.metadata = MetaData()
        self.items_table = Table(
            "saathride_items",
            self.metadata,
            Column("pk", String(255), primary_key=True),
            Column("sk", String(255), primary_key=True),
            Column("gsi1pk", String(255), nullable=True),
            Column("gsi1sk", String(255), nullable=True),
            Column("gsi2pk", String(255), nullable=True),
            Column("gsi2sk", String(255), nullable=True),
            Column("gsi3pk", String(255), nullable=True),
            Column("gsi3sk", String(255), nullable=True),
            Column("entity_type", String(64), nullable=True),
            Column("ttl", BigInteger, nullable=True),
            Column("data_json", Text, nullable=False),
            Index("ix_saathride_gsi1", "gsi1pk", "gsi1sk"),
            Index("ix_saathride_gsi2", "gsi2pk", "gsi2sk"),
            Index("ix_saathride_gsi3", "gsi3pk", "gsi3sk"),
        )
        self.metadata.create_all(self.engine)
        self.meta = _SQLTableMeta(SQLClientAdapter(self))

    def _get_row_conn(self, conn: Any, pk: str, sk: str) -> dict[str, Any] | None:
        now_epoch = int(time.time())
        stmt = select(self.items_table.c.data_json, self.items_table.c.ttl).where(
            and_(
                self.items_table.c.pk == pk,
                self.items_table.c.sk == sk,
                or_(self.items_table.c.ttl.is_(None), self.items_table.c.ttl > now_epoch),
            )
        )
        row = conn.execute(stmt).first()
        if row is None:
            return None
        return json.loads(row.data_json)

    def _upsert_row_conn(self, conn: Any, item: dict[str, Any]) -> None:
        plain = _to_plain(item)
        conn.execute(
            delete(self.items_table).where(
                and_(
                    self.items_table.c.pk == plain["PK"],
                    self.items_table.c.sk == plain["SK"],
                )
            )
        )
        conn.execute(
            self.items_table.insert().values(
                pk=plain["PK"],
                sk=plain["SK"],
                gsi1pk=plain.get("GSI1PK"),
                gsi1sk=plain.get("GSI1SK"),
                gsi2pk=plain.get("GSI2PK"),
                gsi2sk=plain.get("GSI2SK"),
                gsi3pk=plain.get("GSI3PK"),
                gsi3sk=plain.get("GSI3SK"),
                entity_type=plain.get("entity_type"),
                ttl=plain.get("ttl"),
                data_json=json.dumps(plain),
            )
        )

    def _delete_row_conn(self, conn: Any, pk: str, sk: str) -> None:
        conn.execute(
            delete(self.items_table).where(
                and_(self.items_table.c.pk == pk, self.items_table.c.sk == sk)
            )
        )

    def get_item(self, *, Key: dict[str, str]) -> dict[str, Any]:
        with self.engine.connect() as conn:
            item = self._get_row_conn(conn, Key["PK"], Key["SK"])
        return {"Item": item} if item is not None else {}

    def put_item(
        self,
        *,
        Item: dict[str, Any],
        ConditionExpression: str | None = None,
        ExpressionAttributeNames: dict[str, str] | None = None,
        ExpressionAttributeValues: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        plain = _to_plain(Item)
        with self.engine.begin() as conn:
            if ConditionExpression:
                existing = self._get_row_conn(conn, plain["PK"], plain["SK"])
                if not _eval_condition(
                    ConditionExpression,
                    existing,
                    ExpressionAttributeNames,
                    ExpressionAttributeValues,
                ):
                    raise _client_error(
                        "ConditionalCheckFailedException",
                        "Conditional check failed on PutItem.",
                        "PutItem",
                    )
            self._upsert_row_conn(conn, plain)
        return {}

    def query(
        self,
        *,
        KeyConditionExpression: Any,
        IndexName: str | None = None,
        Limit: int | None = None,
        ScanIndexForward: bool = True,
    ) -> dict[str, Any]:
        col_map = {
            "PK": self.items_table.c.pk,
            "SK": self.items_table.c.sk,
            "GSI1PK": self.items_table.c.gsi1pk,
            "GSI1SK": self.items_table.c.gsi1sk,
            "GSI2PK": self.items_table.c.gsi2pk,
            "GSI2SK": self.items_table.c.gsi2sk,
            "GSI3PK": self.items_table.c.gsi3pk,
            "GSI3SK": self.items_table.c.gsi3sk,
        }
        sk_col = {
            None: self.items_table.c.sk,
            "GSI1": self.items_table.c.gsi1sk,
            "GSI2": self.items_table.c.gsi2sk,
            "GSI3": self.items_table.c.gsi3sk,
        }[IndexName]

        def build_clause(expr: Any) -> Any:
            parsed = expr.get_expression()
            op = parsed["operator"]
            vals = parsed["values"]
            if op == "AND":
                return and_(build_clause(vals[0]), build_clause(vals[1]))
            col_name = vals[0].name
            col = col_map[col_name]
            target = vals[1]
            if op in ("=", "EQ"):
                return col == target
            if op == "begins_with":
                return col.like(f"{target}%")
            raise ValueError(f"Unsupported KeyConditionExpression operator: {op}")

        now_epoch = int(time.time())
        where_clause = and_(
            build_clause(KeyConditionExpression),
            or_(self.items_table.c.ttl.is_(None), self.items_table.c.ttl > now_epoch),
        )
        order_col = sk_col.asc() if ScanIndexForward else sk_col.desc()
        stmt = select(self.items_table.c.data_json).where(where_clause).order_by(order_col)
        if Limit is not None:
            stmt = stmt.limit(Limit)

        with self.engine.connect() as conn:
            rows = conn.execute(stmt).all()
        return {"Items": [json.loads(r.data_json) for r in rows]}
