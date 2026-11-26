from calendar import monthrange
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from .accounting import Dated, Line, Money, Project, ZERO, journal, open_period
from .collections import receipt
from .field import Code, Label, MemberCommand


class Product(Project):
    kind: Literal["ordinary", "special"]
    rate: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)]
    term_months: Annotated[int, Field(ge=0, le=120)]


class OpenAccount(MemberCommand, Dated):
    product_code: Code
    project_code: Code
    nominee: Label | None = None


class AccountDate(Dated):
    savings_id: UUID


class Amount(AccountDate):
    amount: Money


class Adjustment(Amount):
    direction: Literal["increase", "decrease"]
    reason: Label


def product(ctx, body):
    ctx.require((body.kind == "special") == (body.term_months > 0), "invalid_savings_term")
    return ctx.insert("savings_products", code=body.code, name=body.name, kind=body.kind,
                      rate=body.rate, term_months=body.term_months)


def open_account(ctx, body):
    member = ctx.row("members", body.member_id)
    ctx.require(member["active"] and body.business_date >= member["joined_on"], "invalid_enrollment")
    product = ctx.one("select * from savings_products where code = %s", (body.product_code,))
    ctx.require(product["kind"] != "special" or bool(body.nominee), "nominee_required")
    return ctx.insert("savings_accounts", office_code=ctx.office, member_id=body.member_id,
                      product_code=body.product_code, project_code=body.project_code,
                      opened_on=body.business_date, nominee=body.nominee)


def balance(ctx, identity):
    return ctx.one(
        """select coalesce(sum(e.amount), 0.00) as available, max(v.business_date) as latest
           from savings_events e join vouchers v on v.id = e.voucher_id where e.account_id = %s""",
        (identity,),
    )


def transact(ctx, body, action):
    account = ctx.row("savings_accounts", body.savings_id)
    ctx.require(not account["refunded_on"], "savings_closed")
    current = balance(ctx, account["id"])
    ctx.require(body.business_date >= (current["latest"] or account["opened_on"]), "savings_date_out_of_order")
    product = ctx.one("select * from savings_products where code = %s", (account["product_code"],))
    special = product["kind"] == "special"
    liability = "SPECIAL_SAV" if special else "SAVINGS"
    counterparty = "CASH"
    memo = f"Savings {account['id']}"
    if action == "interest":
        month = body.business_date.replace(day=1)
        ctx.require(month > account["opened_on"].replace(day=1), "interest_requires_later_month")
        amount = (current["available"] * product["rate"] / 1200).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP,
        )
        counterparty = "SAV_INT_EXP"
    elif action == "refund":
        start = account["opened_on"]
        year, month_index = divmod(start.year * 12 + start.month - 1 + product["term_months"], 12)
        maturity = date(year, month_index + 1, min(start.day, monthrange(year, month_index + 1)[1]))
        ctx.require(not special or body.business_date >= maturity, "deposit_not_mature")
        amount = -current["available"]
    elif action == "adjustment":
        amount = body.amount if body.direction == "increase" else -body.amount
        memo = body.reason
        counterparty = "SAV_ADJUST"
    else:
        ctx.require(action != "withdrawal" or not special, "use_maturity_refund")
        amount = body.amount if action == "deposit" else -body.amount
    if action == "refund" and amount == 0:
        open_period(ctx, body.business_date)
        ctx.execute("update savings_accounts set refunded_on = %s where id = %s",
                    (body.business_date, account["id"]))
        return ctx.row("savings_accounts", account["id"])
    ctx.require(amount != 0 and current["available"] + amount >= ZERO, "invalid_savings_amount")
    def line(code, signed):
        return Line(account_code=code, debit=max(ZERO, signed), credit=max(ZERO, -signed))
    voucher = journal(ctx, body.business_date, account["project_code"], memo,
                      [line(counterparty, amount), line(liability, -amount)],
                      source=f"savings_{action}")
    ctx.insert("savings_events", voucher_id=voucher["id"], account_id=account["id"], amount=amount)
    if action == "deposit":
        member = ctx.row("members", account["member_id"])
        receipt(ctx, voucher, member["group_id"], "savings", amount)
    if action == "interest":
        ctx.insert("savings_interest_months", account_id=account["id"], month=month, voucher_id=voucher["id"])
    if action == "refund":
        ctx.execute("update savings_accounts set refunded_on = %s where id = %s",
                    (body.business_date, account["id"]))
    return voucher


def accounts(ctx):
    return ctx.execute(
        """select a.*, m.name as member_name, p.kind, coalesce(sum(e.amount), 0.00) as balance
           from savings_accounts a join members m on m.id = a.member_id
           join savings_products p on p.code = a.product_code
           left join savings_events e on e.account_id = a.id where a.office_code = %s
           group by a.id, m.name, p.kind order by m.name, a.id""", (ctx.office,),
    ).fetchall()


def statement(ctx, identity):
    ctx.row("savings_accounts", identity)
    return ctx.execute(
        """select v.id, v.source, v.business_date, v.memo, e.amount from savings_events e
           join vouchers v on v.id = e.voucher_id where e.account_id = %s
           order by v.business_date, v.posted_at, v.id""", (identity,),
    ).fetchall()
