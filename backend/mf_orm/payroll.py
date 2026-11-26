from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated
from uuid import UUID

from pydantic import Field

from .accounting import Dated, Line, Money, journal
from .field import Code, OfficeCommand


class Run(Dated):
    employee_id: UUID
    project_code: Code
    gross: Money
    deductions: Money


class Approval(OfficeCommand):
    payroll_id: UUID


class Payment(Approval, Dated):
    pass


class Target(Dated):
    officer_id: UUID
    project_code: Code
    target: Money
    rate: Annotated[Decimal, Field(gt=0, le=100, decimal_places=2)]


class Incentive(Dated):
    target_id: UUID


def run(ctx, body):
    ctx.one("select user_id from staff where user_id = %s and office_code = %s and active",
            (body.employee_id, ctx.office))
    ctx.require(body.gross > body.deductions, "invalid_payroll_amount")
    return ctx.insert("payroll_runs", office_code=ctx.office, employee_id=body.employee_id,
                      project_code=body.project_code, month=body.business_date.replace(day=1),
                      gross=body.gross, deductions=body.deductions, created_by=ctx.actor)


def approve(ctx, body):
    row = ctx.row("payroll_runs", body.payroll_id)
    ctx.require(not row["approved_by"] and row["created_by"] != ctx.actor and row["employee_id"] != ctx.actor,
                "separate_approver_required")
    return ctx.one("update payroll_runs set approved_by = %s where id = %s returning *", (ctx.actor, row["id"]))


def pay(ctx, body):
    row = ctx.row("payroll_runs", body.payroll_id)
    ctx.require(row["approved_by"] and not row["voucher_id"] and row["employee_id"] != ctx.actor
                and body.business_date >= row["month"],
                "payroll_not_payable")
    lines = [Line(account_code="SALARY_EXP", debit=row["gross"]),
             Line(account_code="CASH", credit=row["gross"] - row["deductions"])]
    if row["deductions"]:
        lines.append(Line(account_code="PAYROLL_PAY", credit=row["deductions"]))
    voucher = journal(ctx, body.business_date, row["project_code"], f"Payroll {row['id']}", lines, source="payroll")
    ctx.execute("update payroll_runs set voucher_id = %s where id = %s", (voucher["id"], row["id"]))
    return voucher


def target(ctx, body):
    ctx.one("select user_id from staff where user_id = %s and office_code = %s and active "
            "and role = 'credit_officer'", (body.officer_id, ctx.office))
    ctx.require(body.target > 0, "positive_amount_required")
    month = body.business_date.replace(day=1)
    closed = ctx.execute("select 1 from closed_periods where office_code = %s and month = %s",
                         (ctx.office, month)).fetchone()
    ctx.require(not closed, "period_closed")
    return ctx.insert("officer_targets", office_code=ctx.office, officer_id=body.officer_id,
                      project_code=body.project_code, month=month,
                      target=body.target, rate=body.rate, created_by=ctx.actor)


def incentive(ctx, body):
    target = ctx.row("officer_targets", body.target_id)
    ctx.require(not target["voucher_id"] and target["officer_id"] != ctx.actor, "incentive_not_payable")
    ctx.one("select month from closed_periods where office_code = %s and month = %s", (ctx.office, target["month"]))
    ctx.require(body.business_date.replace(day=1) > target["month"], "incentive_after_target_month")
    actual = ctx.one(
        """
        with latest as (
            select distinct on (h.business_date, h.group_id) h.*
            from cash_handovers h join closed_days d using (office_code, business_date)
            where h.office_code = %s and h.category = 'loan' and h.business_date >= %s
              and h.business_date < %s + interval '1 month'
            order by h.business_date, h.group_id, h.version desc
        )
        select coalesce(sum(l.received), 0) as total from latest l where l.officer_id = %s
        """,
        (ctx.office, target["month"], target["month"], target["officer_id"]),
    )["total"]
    amount = ((actual - target["target"]) * target["rate"] / 100).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP,
    )
    ctx.require(amount > 0, "incentive_target_not_exceeded")
    voucher = journal(ctx, body.business_date, target["project_code"], f"Incentive {target['id']}", [
        Line(account_code="INCENTIVE_EXP", debit=amount), Line(account_code="CASH", credit=amount),
    ], source="incentive")
    ctx.execute("update officer_targets set actual = %s, voucher_id = %s where id = %s",
                (actual, voucher["id"], target["id"]))
    return voucher
