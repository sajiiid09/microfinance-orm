from datetime import date
from uuid import UUID

from .accounting import Dated, Line, Money, Project, journal
from .field import Code, Label, MemberCommand, OfficeCommand


class Product(Project):
    premium: Money
    benefit_limit: Money


class Policy(MemberCommand, Dated):
    product_code: Code
    project_code: Code


class Premium(Dated):
    policy_id: UUID


class Claim(Premium):
    amount: Money
    reason: Label


class Decision(OfficeCommand):
    claim_id: UUID


class Payout(Decision, Dated):
    pass


def product(ctx, body):
    ctx.require(body.premium > 0 and body.benefit_limit > 0, "positive_amount_required")
    return ctx.insert("insurance_products", code=body.code, name=body.name, premium=body.premium,
                      benefit_limit=body.benefit_limit)


def open_policy(ctx, body):
    member = ctx.row("members", body.member_id)
    ctx.require(member["active"] and body.business_date >= member["joined_on"], "invalid_enrollment")
    return ctx.insert("insurance_policies", office_code=ctx.office, member_id=body.member_id,
                      product_code=body.product_code, project_code=body.project_code,
                      opened_on=body.business_date)


def premium(ctx, body):
    policy = ctx.row("insurance_policies", body.policy_id)
    ctx.require(body.business_date >= policy["opened_on"], "date_before_policy")
    amount = ctx.one("select premium from insurance_products where code = %s", (policy["product_code"],))["premium"]
    voucher = journal(ctx, body.business_date, policy["project_code"], f"Premium {policy['id']}", [
        Line(account_code="CASH", debit=amount), Line(account_code="INS_PREMIUM", credit=amount),
    ], source="insurance_premium")
    ctx.insert("insurance_premiums", policy_id=policy["id"], month=body.business_date.replace(day=1),
               voucher_id=voucher["id"])
    return voucher


def file_claim(ctx, body):
    policy = ctx.row("insurance_policies", body.policy_id)
    covered = ctx.execute(
        """select 1 from insurance_premiums p join vouchers v on v.id = p.voucher_id
           where p.policy_id = %s and p.month = %s and v.business_date <= %s""",
        (policy["id"], body.business_date.replace(day=1), body.business_date),
    ).fetchone()
    ctx.require(covered and body.business_date >= policy["opened_on"] and body.amount > 0, "claim_not_covered")
    return ctx.insert("insurance_claims", office_code=ctx.office, policy_id=policy["id"],
                      claim_date=body.business_date, amount=body.amount, reason=body.reason, filed_by=ctx.actor)


def decide(ctx, body, approve):
    claim = ctx.row("insurance_claims", body.claim_id)
    ctx.require(claim["status"] == "filed" and claim["filed_by"] != ctx.actor, "separate_claim_reviewer_required")
    if approve:
        policy = ctx.row("insurance_policies", claim["policy_id"])
        limit = ctx.one("select benefit_limit from insurance_products where code = %s", (policy["product_code"],))
        used = ctx.one("select coalesce(sum(amount), 0) as amount from insurance_claims "
                       "where policy_id = %s and status in ('approved','paid')", (policy["id"],))
        ctx.require(claim["amount"] + used["amount"] <= limit["benefit_limit"], "insurance_limit_exceeded")
    return ctx.one("update insurance_claims set status = %s, decided_by = %s where id = %s returning *",
                   ("approved" if approve else "rejected", ctx.actor, claim["id"]))


def pay(ctx, body):
    claim = ctx.row("insurance_claims", body.claim_id)
    ctx.require(claim["status"] == "approved" and body.business_date >= claim["claim_date"], "claim_not_payable")
    policy = ctx.row("insurance_policies", claim["policy_id"])
    voucher = journal(ctx, body.business_date, policy["project_code"], f"Claim {claim['id']}", [
        Line(account_code="INS_CLAIM", debit=claim["amount"]), Line(account_code="CASH", credit=claim["amount"]),
    ], source="insurance_claim")
    ctx.execute("update insurance_claims set status = 'paid', voucher_id = %s where id = %s",
                (voucher["id"], claim["id"]))
    return voucher
