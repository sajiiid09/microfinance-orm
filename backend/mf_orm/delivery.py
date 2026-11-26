import csv
import hashlib
import io
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import HTTPException
from pydantic import Field, ValidationError

from . import field, lending

BranchRole = Literal["credit_officer", "supervisor", "cashier", "accountant", "specialist"]


class Import(field.OfficeCommand):
    content: Annotated[str, Field(min_length=1, max_length=120_000)]


class Wallet(lending.Amount):
    reference: field.Code
    outcome: Literal["confirmed", "declined"]


class StaffAccess(field.OfficeCommand):
    staff_id: UUID
    role: BranchRole
    active: bool
    reason: field.Label


def change_staff(ctx, body):
    ctx.one("select user_id from staff where user_id = %s and office_code = %s", (body.staff_id, ctx.office))
    try:
        return ctx.one("select * from change_branch_staff(%s,%s,%s,%s,%s,%s)",
                       (ctx.actor, ctx.office, body.staff_id, body.role, body.active, body.reason))
    except psycopg.errors.NoDataFound as error:
        raise HTTPException(404, "record_not_found") from error
    except psycopg.errors.InsufficientPrivilege as error:
        raise HTTPException(403, "role_access_required") from error


def require_simulation(ctx):
    if not ctx.simulation_enabled:
        raise HTTPException(403, "simulation_disabled")


def external_event(ctx, body, channel):
    fingerprint = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    prior = ctx.execute("select * from provider_events where office_code = %s and channel = %s and reference = %s",
                        (ctx.office, channel, body.reference)).fetchone()
    if prior:
        ctx.require(prior["fingerprint"] == fingerprint, "provider_reference_conflict")
        return {**prior, "duplicate": True}
    reason = None
    voucher = None
    if body.outcome == "declined":
        reason = "provider_declined"
    else:
        try:
            with ctx.connection.transaction():
                voucher = lending.service(ctx, body, "repayment")
        except HTTPException as error:
            reason = error.detail
        except (psycopg.errors.ForeignKeyViolation, psycopg.errors.CheckViolation):
            reason = "invalid_financial_reference"
    return ctx.insert("provider_events", office_code=ctx.office, channel=channel, reference=body.reference,
                      fingerprint=fingerprint, status="rejected" if reason else "applied", reason=reason,
                      voucher_id=voucher["id"] if voucher else None, actor=ctx.actor)


def wallet(ctx, body):
    require_simulation(ctx)
    return external_event(ctx, body, "wallet")


def import_csv(ctx, body, channel):
    require_simulation(ctx)
    required = ({"name", "group_id", "joined_on"} if channel == "member_csv"
                else {"loan_id", "business_date", "amount", "reference"})
    allowed = required | ({"phone"} if channel == "member_csv" else set())
    try:
        reader = csv.DictReader(io.StringIO(body.content.lstrip("\ufeff"), newline=""), strict=True)
        headers = reader.fieldnames or []
        rows = list(reader)
    except csv.Error as error:
        raise HTTPException(422, "invalid_csv") from error
    if not required <= set(headers) <= allowed or len(set(headers)) != len(headers) or not 1 <= len(rows) <= 100:
        raise HTTPException(422, "invalid_csv_headers_or_size")
    batch = ctx.insert("import_batches", office_code=ctx.office, channel=channel, actor=ctx.actor)
    results = []
    for number, row in enumerate(rows, 2):
        reason, record_id, status = process_row(ctx, row, channel)
        results.append(ctx.insert("import_rows", batch_id=batch["id"], row_number=number,
                                  status=status, reason=reason, record_id=record_id))
    return {"batch": batch, "rows": results}


def process_row(ctx, row, channel):
    if None in row or None in row.values():
        return "invalid_row_columns", None, "rejected"
    try:
        with ctx.connection.transaction():
            if channel == "member_csv":
                result = field.enroll(ctx, field.Enrollment.model_validate({**row, "office": ctx.office}))
                return None, result["id"], "applied"
            event = external_event(ctx, Wallet.model_validate({
                **row, "office": ctx.office, "outcome": "confirmed",
            }), "handheld")
            status = "duplicate" if event.get("duplicate") else event["status"]
            return event["reason"], event["id"], status
    except ValidationError:
        return "invalid_row_values", None, "rejected"
    except HTTPException as error:
        return error.detail, None, "rejected"
    except (psycopg.errors.CheckViolation, psycopg.errors.ForeignKeyViolation, psycopg.errors.UniqueViolation):
        return "invalid_reference_or_value", None, "rejected"


def history(ctx, import_channels, event_channels):
    return {
        "imports": ctx.execute("select * from import_batches where office_code = %s order by created_at desc limit 25",
                               (ctx.office,)).fetchall(),
        "provider_events": ctx.execute(
            "select id, channel, reference, status, reason, voucher_id, created_at from provider_events "
            "where office_code = %s and channel = any(%s) order by created_at desc limit 50",
            (ctx.office, event_channels),
        ).fetchall(),
    }
