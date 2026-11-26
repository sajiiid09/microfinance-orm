from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from .field import Code, Label, OfficeCommand

Money = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
ZERO = Decimal("0.00")


class Project(OfficeCommand):
    code: Code
    name: Label


class Account(Project):
    kind: Literal["asset", "liability", "equity", "income", "expense"]


class Dated(OfficeCommand):
    business_date: date


class Line(BaseModel):
    account_code: Code
    debit: Money = ZERO
    credit: Money = ZERO


class Voucher(Dated):
    project_code: Code
    memo: Label
    lines: Annotated[list[Line], Field(min_length=2, max_length=100)]


class VoucherAction(OfficeCommand):
    voucher_id: UUID


class Reversal(Dated, VoucherAction):
    memo: Label


def add_account(ctx, body):
    return ctx.insert("accounts", code=body.code, name=body.name, kind=body.kind)


def add_project(ctx, body):
    return ctx.insert("projects", code=body.code, name=body.name)


def open_period(ctx, day):
    closed = ctx.execute("select 1 from closed_periods where office_code = %s and month = %s",
                         (ctx.office, day.replace(day=1))).fetchone()
    ctx.require(not closed, "period_closed")
    day_closed = ctx.execute("select 1 from closed_days where office_code = %s and business_date = %s",
                             (ctx.office, day)).fetchone()
    ctx.require(not day_closed, "day_closed")


def close(ctx, body):
    month = body.business_date.replace(day=1)
    pending = ctx.execute(
        """select 1 from collection_receipts r where r.office_code = %s
            and r.business_date >= %s and r.business_date < %s + interval '1 month'
            and not exists (select 1 from closed_days c where c.office_code = r.office_code
                            and c.business_date = r.business_date)
            union all
            select 1 from vouchers where office_code = %s and status <> 'posted'
            and business_date >= %s and business_date < %s + interval '1 month' limit 1""",
        (ctx.office, month, month) * 2,
    ).fetchone()
    ctx.require(not pending, "open_work_prevents_month_close")
    return ctx.insert("closed_periods", office_code=ctx.office,
                      month=body.business_date.replace(day=1), actor=ctx.actor)


def journal(ctx, day, project, memo, lines, source="manual", reverses=None):
    open_period(ctx, day)
    ctx.require(all((line.debit > 0) != (line.credit > 0) for line in lines), "invalid_line")
    debit = sum(line.debit for line in lines)
    ctx.require(debit > 0 and debit == sum(line.credit for line in lines), "unbalanced_voucher")
    posted = source != "manual"
    posted_at = ctx.one("select now() as timestamp")["timestamp"] if posted else None
    voucher = ctx.insert(
        "vouchers", office_code=ctx.office, project_code=project, business_date=day,
        memo=memo, source=source, status="posted" if posted else "draft",
        created_by=ctx.actor, posted_by=ctx.actor if posted else None,
        posted_at=posted_at, reverses=reverses,
    )
    for position, line in enumerate(lines, start=1):
        ctx.insert("voucher_lines", voucher_id=voucher["id"], position=position,
                   account_code=line.account_code, debit=line.debit, credit=line.credit)
    return voucher


def draft(ctx, body):
    return journal(ctx, body.business_date, body.project_code, body.memo, body.lines)


def advance(ctx, body, action):
    voucher = ctx.row("vouchers", body.voucher_id)
    open_period(ctx, voucher["business_date"])
    if action == "approve":
        ctx.require(voucher["status"] == "draft", "voucher_not_draft")
        ctx.require(voucher["created_by"] != ctx.actor, "separate_approver_required")
        ctx.execute("update vouchers set status = 'approved', approved_by = %s where id = %s",
                    (ctx.actor, body.voucher_id))
    else:
        ctx.require(voucher["status"] == "approved", "voucher_not_approved")
        ctx.execute("update vouchers set status = 'posted', posted_by = %s, posted_at = now() where id = %s",
                    (ctx.actor, body.voucher_id))
    return ctx.row("vouchers", body.voucher_id)


def reverse_journal(ctx, original, day, memo):
    ctx.require(original["status"] == "posted", "voucher_not_posted")
    ctx.require(day >= original["business_date"], "reversal_before_original")
    lines = ctx.execute("select * from voucher_lines where voucher_id = %s order by position",
                        (original["id"],)).fetchall()
    return journal(ctx, day, original["project_code"], memo, [
        Line(account_code=line["account_code"], debit=line["credit"], credit=line["debit"])
        for line in lines
    ], source="reversal", reverses=original["id"])


def reverse_manual(ctx, body):
    original = ctx.row("vouchers", body.voucher_id)
    ctx.require(original["source"] == "manual", "use_source_reversal")
    return reverse_journal(ctx, original, body.business_date, body.memo)


def ledger(ctx, through):
    parameters = (ctx.office, through, through)
    where = "v.office_code = %s and v.status = 'posted' and (%s::date is null or v.business_date <= %s)"
    return {
        "entries": ctx.execute(
            "select v.id, v.business_date, v.project_code, v.memo, v.source, v.reverses, "
            "l.position, l.account_code, l.debit, l.credit from vouchers v "
            f"join voucher_lines l on l.voucher_id = v.id where {where} "
            "order by v.business_date, v.id, l.position", parameters,
        ).fetchall(),
        "trial_balance": ctx.execute(
            "select a.code, a.name, sum(l.debit) as debit, sum(l.credit) as credit "
            "from vouchers v join voucher_lines l on l.voucher_id = v.id "
            f"join accounts a on a.code = l.account_code where {where} group by a.code order by a.code",
            parameters,
        ).fetchall(),
    }
