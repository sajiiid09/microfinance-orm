from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated
from uuid import UUID

from pydantic import Field

from .accounting import Dated, Line, Money, ZERO, journal, reverse_journal
from .collections import receipt
from .field import Code, Label, MemberCommand, OfficeCommand

CENT = Decimal("0.01")


class Product(OfficeCommand):
    code: Code
    name: Label
    rate: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)]
    installments: Annotated[int, Field(ge=1, le=52)]


class Proposal(MemberCommand):
    product_code: Code
    project_code: Code
    principal: Money


class LoanAction(OfficeCommand):
    loan_id: UUID


class LoanDated(Dated, LoanAction):
    pass


class Amount(LoanDated):
    amount: Money


class Correction(LoanDated):
    voucher_id: UUID
    reason: Label


def product(ctx, body):
    return ctx.insert("loan_products", code=body.code, name=body.name,
                      rate=body.rate, installments=body.installments)


def propose(ctx, body):
    member = ctx.row("members", body.member_id)
    ctx.require(member["active"], "inactive_member")
    terms = ctx.one("select * from loan_products where code = %s", (body.product_code,))
    ctx.require(body.principal >= CENT * terms["installments"], "principal_too_small")
    return ctx.insert(
        "loans", office_code=ctx.office, member_id=body.member_id,
        project_code=body.project_code, product_code=body.product_code,
        principal=body.principal, rate=terms["rate"], installments=terms["installments"],
        status="proposed", created_by=ctx.actor,
    )


def decide(ctx, body, status):
    loan = ctx.row("loans", body.loan_id)
    ctx.require(loan["status"] == "proposed", "loan_not_proposed")
    ctx.require(loan["created_by"] != ctx.actor, "separate_approver_required")
    ctx.execute("update loans set status = %s, approved_by = %s where id = %s",
                (status, ctx.actor, loan["id"]))
    return ctx.row("loans", body.loan_id)


def split(amount, count):
    cents = int(amount / CENT)
    quotient, remainder = divmod(cents, count)
    return [CENT * (quotient + (index < remainder)) for index in range(count)]


def disburse(ctx, body):
    loan = ctx.row("loans", body.loan_id)
    ctx.require(loan["status"] == "approved", "loan_not_approved")
    member = ctx.row("members", loan["member_id"])
    ctx.require(member["active"] and body.business_date >= member["joined_on"], "invalid_disbursement_date")
    principal, count = loan["principal"], loan["installments"]
    interest = (principal * loan["rate"] / 100).quantize(CENT, rounding=ROUND_HALF_UP)
    voucher = journal(ctx, body.business_date, loan["project_code"], f"Loan {loan['id']}", [
        Line(account_code="LOAN", debit=principal), Line(account_code="CASH", credit=principal),
    ], source="disbursement")
    for index, (principal_part, interest_part) in enumerate(
        zip(split(principal, count), split(interest, count)), start=1,
    ):
        ctx.insert("installments", loan_id=loan["id"], number=index,
                   due_date=body.business_date + timedelta(weeks=index),
                   principal=principal_part, interest=interest_part)
    ctx.execute("update loans set status = 'active', disbursed_on = %s, disbursement_id = %s where id = %s",
                (body.business_date, voucher["id"], loan["id"]))
    return ctx.row("loans", loan["id"])


def balance(ctx, loan_id):
    return ctx.one(
        """
        select s.principal - e.principal as principal, s.interest - e.interest as interest
        from (select coalesce(sum(principal),0) principal, coalesce(sum(interest),0) interest
              from installments where loan_id = %s) s
        cross join (select coalesce(sum(principal),0) principal, coalesce(sum(interest),0) interest
                    from loan_events where loan_id = %s) e
        """, (loan_id, loan_id),
    )



def require_ordered_date(ctx, loan, business_date):
    latest = ctx.one(
        "select greatest(%s::date, max(v.business_date)) as day from loan_events e "
        "join vouchers v on v.id = e.voucher_id where e.loan_id = %s",
        (loan["disbursed_on"], loan["id"]),
    )["day"]
    ctx.require(business_date >= latest, "loan_event_out_of_order")

def service(ctx, body, action):
    loan = ctx.row("loans", body.loan_id)
    ctx.require(loan["status"] == "active", "loan_not_active")
    require_ordered_date(ctx, loan, body.business_date)
    due = balance(ctx, loan["id"])
    if action == "repayment":
        ctx.require(0 < body.amount <= due["principal"] + due["interest"], "invalid_repayment_amount")
        interest = min(body.amount, due["interest"])
        principal = body.amount - interest
        lines = [Line(account_code="CASH", debit=body.amount)]
        if principal:
            lines.append(Line(account_code="LOAN", credit=principal))
        if interest:
            lines.append(Line(account_code="INTEREST", credit=interest))
    elif action == "waiver":
        # Waive principal through an expense posting. Unearned interest is handled at write-off.
        ctx.require(0 < body.amount <= due["principal"], "invalid_waiver_amount")
        principal, interest = body.amount, ZERO
        lines = [Line(account_code="LOSS", debit=principal), Line(account_code="LOAN", credit=principal)]
    else:
        principal, interest = due["principal"], due["interest"]
        ctx.require(principal > 0, "no_principal_to_write_off")
        lines = [Line(account_code="LOSS", debit=principal), Line(account_code="LOAN", credit=principal)]
    voucher = journal(ctx, body.business_date, loan["project_code"], f"Loan {loan['id']}", lines, source=action)
    ctx.insert("loan_events", voucher_id=voucher["id"], loan_id=loan["id"], principal=principal, interest=interest)
    if action == "repayment":
        member = ctx.row("members", loan["member_id"])
        receipt(ctx, voucher, member["group_id"], "loan", body.amount)
    if principal == due["principal"] and interest == due["interest"]:
        status = "written_off" if action == "write_off" else "settled"
        ctx.execute("update loans set status = %s where id = %s", (status, loan["id"]))
    return voucher


def correct(ctx, body):
    loan = ctx.row("loans", body.loan_id)
    original = ctx.row("vouchers", body.voucher_id)
    ctx.require(loan["status"] in {"active", "settled", "written_off"}, "loan_cannot_be_corrected")
    # A transferred member's original portfolio remains visible, but corrections require
    # the member to be back in the originating office before reopening exposure.
    ctx.row("members", loan["member_id"])
    require_ordered_date(ctx, loan, body.business_date)
    if original["id"] == loan["disbursement_id"]:
        remaining = ctx.execute(
            "select 1 from loan_events e join vouchers v on v.id = e.voucher_id "
            "where e.loan_id = %s and v.source <> 'reversal' "
            "and not exists (select 1 from vouchers r where r.reverses = v.id)", (loan["id"],),
        ).fetchone()
        ctx.require(not remaining, "reverse_servicing_first")
        voucher = reverse_journal(ctx, original, body.business_date, body.reason)
        ctx.execute("update loans set status = 'cancelled' where id = %s", (loan["id"],))
        return voucher
    event = ctx.one(
        "select e.* from loan_events e join vouchers v on v.id = e.voucher_id "
        "where e.loan_id = %s and v.source <> 'reversal' "
        "and not exists (select 1 from vouchers r where r.reverses = v.id) "
        "order by v.business_date desc, v.posted_at desc, v.id desc limit 1", (loan["id"],),
    )
    ctx.require(event["voucher_id"] == original["id"], "reverse_latest_event_first")
    voucher = reverse_journal(ctx, original, body.business_date, body.reason)
    ctx.insert("loan_events", voucher_id=voucher["id"], loan_id=loan["id"],
               principal=-event["principal"], interest=-event["interest"])
    original_receipt = ctx.execute("select * from collection_receipts where voucher_id = %s",
                                   (original["id"],)).fetchone()
    if original["source"] == "repayment":
        member = ctx.row("members", loan["member_id"])
        group_id = original_receipt["group_id"] if original_receipt else member["group_id"]
        receipt(ctx, voucher, group_id, "loan", -(event["principal"] + event["interest"]))
    ctx.execute("update loans set status = 'active' where id = %s", (loan["id"],))
    return voucher


def detail(ctx, loan_id):
    loan = ctx.row("loans", loan_id)
    return {
        "loan": loan,
        "balance": balance(ctx, loan_id) if loan["disbursed_on"] and loan["status"] != "cancelled" else None,
        "schedule": ctx.execute("select * from installments where loan_id = %s order by number", (loan_id,)).fetchall(),
        "history": ctx.execute(
            "select e.*, v.business_date, v.source, v.reverses from loan_events e "
            "join vouchers v on v.id = e.voucher_id where e.loan_id = %s "
            "order by v.business_date, v.posted_at, v.id", (loan_id,),
        ).fetchall(),
    }


def dashboard(ctx, day):
    """Branch loan KPIs and twelve-month series through the given business date."""
    counts = ctx.one(
        """
        select count(*) filter (where status = 'proposed') as proposed,
               count(*) filter (where status = 'approved') as approved,
               count(*) filter (where status = 'active') as active
        from loans where office_code = %s
        """, (ctx.office,),
    )
    counts["arrears"] = ctx.one(
        """
        select count(*) as arrears from loans l
        cross join lateral (select coalesce(sum(principal + interest), 0) as amount from installments
                            where loan_id = l.id and due_date <= %s) due
        cross join lateral (select coalesce(sum(e.principal + e.interest), 0) as amount from loan_events e
                            join vouchers v on v.id = e.voucher_id
                            where e.loan_id = l.id and v.business_date <= %s) paid
        where l.office_code = %s and l.status = 'active' and due.amount > paid.amount
        """, (day, day, ctx.office),
    )["arrears"]
    start = date(day.year - 1, day.month, 1) if day.month == 12 else date(day.year - 1, day.month + 1, 1)
    disbursed = ctx.execute(
        """
        select to_char(d.business_date, 'YYYY-MM') as month, l.product_code, sum(l.principal) as principal
        from loans l join vouchers d on d.id = l.disbursement_id
        where l.office_code = %s and d.business_date between %s and %s
          and not exists (select 1 from vouchers r where r.reverses = d.id and r.business_date <= %s)
        group by 1, 2 order by 1, 2
        """, (ctx.office, start, day, day),
    ).fetchall()
    collected = ctx.execute(
        """
        select to_char(v.business_date, 'YYYY-MM') as month,
               sum(e.principal) as principal, sum(e.interest) as interest
        from loan_events e join loans l on l.id = e.loan_id join vouchers v on v.id = e.voucher_id
        left join vouchers o on o.id = v.reverses
        where l.office_code = %s and coalesce(o.source, v.source) = 'repayment'
          and v.business_date between %s and %s
        group by 1 order by 1
        """, (ctx.office, start, day),
    ).fetchall()
    return {"day": day, "counts": counts, "disbursed": disbursed, "collected": collected}
