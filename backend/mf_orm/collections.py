from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from .accounting import Dated, open_period
from .field import Label


class Handover(Dated):
    group_id: UUID
    officer_id: UUID
    category: Literal["loan", "savings"]
    received: Annotated[Decimal, Field(max_digits=16, decimal_places=2, allow_inf_nan=False)]
    reason: Label


def receipt(ctx, voucher, group_id, category, amount):
    ctx.insert("collection_receipts", voucher_id=voucher["id"], office_code=ctx.office,
               group_id=group_id, business_date=voucher["business_date"],
               category=category, amount=amount)


def sheet(ctx, day: date):
    return ctx.execute(
        """
        with receipts as (
            select group_id, category, sum(amount) as total
            from collection_receipts where office_code = %s and business_date = %s
            group by group_id, category
        ), handovers as (
            select distinct on (group_id, category) group_id, category, expected, received, version
            from cash_handovers where office_code = %s and business_date = %s
            order by group_id, category, version desc
        )
        select g.id as group_id, g.name, k.category, coalesce(r.total, 0.00) as expected,
            h.received, h.version, (h.received is not null and h.received = coalesce(r.total, 0)
                                  and h.expected = coalesce(r.total, 0)) as reconciled
        from (select group_id, category from receipts union select group_id, category from handovers) k
        join field_groups g on g.id = k.group_id
        left join receipts r on r.group_id = k.group_id and r.category = k.category
        left join handovers h on h.group_id = k.group_id and h.category = k.category
        order by g.name, k.category
        """,
        (ctx.office, day, ctx.office, day),
    ).fetchall()


def handover(ctx, body):
    open_period(ctx, body.business_date)
    group = ctx.row("field_groups", body.group_id)
    ctx.require(not group["officer_id"] or group["officer_id"] == body.officer_id,
                "handover_officer_must_match_assignment")
    ctx.one("select user_id from staff where user_id = %s and office_code = %s and active "
            "and role = 'credit_officer'", (body.officer_id, ctx.office))
    totals = ctx.one(
        """select (select coalesce(sum(amount), 0) from collection_receipts
                  where office_code = %s and business_date = %s and group_id = %s and category = %s) as expected,
                  (select coalesce(max(version), 0) from cash_handovers
                  where office_code = %s and business_date = %s and group_id = %s and category = %s) as version""",
        (ctx.office, body.business_date, body.group_id, body.category) * 2,
    )
    return ctx.insert("cash_handovers", office_code=ctx.office, group_id=body.group_id,
                      business_date=body.business_date, category=body.category, officer_id=body.officer_id,
                      received=body.received, expected=totals["expected"], version=totals["version"] + 1,
                      reason=body.reason, actor=ctx.actor)


def close_day(ctx, body):
    open_period(ctx, body.business_date)
    draft = ctx.execute("select 1 from vouchers where office_code = %s and business_date = %s "
                        "and status <> 'posted' limit 1", (ctx.office, body.business_date)).fetchone()
    ctx.require(not draft, "unposted_vouchers_prevent_close")
    rows = sheet(ctx, body.business_date)
    ctx.require(all(row["reconciled"] for row in rows), "unreconciled_collections")
    mismatch = ctx.execute(
        """select 1 from collection_receipts r join voucher_lines l on l.voucher_id = r.voucher_id
           where r.office_code = %s and r.business_date = %s group by r.voucher_id, r.amount
           having sum(case when l.account_code = 'CASH' then l.debit-l.credit else 0 end) <> r.amount""",
        (ctx.office, body.business_date),
    ).fetchone()
    ctx.require(not mismatch, "collection_ledger_mismatch")
    return ctx.insert("closed_days", office_code=ctx.office, business_date=body.business_date,
                      collection_total=sum((row["expected"] for row in rows), Decimal("0.00")),
                      actor=ctx.actor)
