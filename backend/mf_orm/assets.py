from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated
from uuid import UUID

from pydantic import Field

from .accounting import Dated, Line, Money, ZERO, journal
from .field import Code, Label


class Acquisition(Dated):
    code: Code
    name: Label
    location: Label
    project_code: Code
    cost: Money
    useful_months: Annotated[int, Field(ge=1, le=240)]


class AssetDate(Dated):
    asset_id: UUID


class Disposal(AssetDate):
    proceeds: Money


def acquire(ctx, body):
    ctx.require(body.cost >= Decimal("0.01") * body.useful_months, "asset_cost_too_small")
    voucher = journal(ctx, body.business_date, body.project_code, f"Acquire {body.code}", [
        Line(account_code="ASSETS", debit=body.cost), Line(account_code="CASH", credit=body.cost),
    ], source="asset_acquisition")
    return ctx.insert("assets", office_code=ctx.office, code=body.code, name=body.name,
                      location=body.location, project_code=body.project_code, acquired_on=body.business_date,
                      cost=body.cost, useful_months=body.useful_months, acquisition_id=voucher["id"])


def accumulated(ctx, asset):
    return ctx.one(
        """select coalesce(sum(d.amount), 0.00) as total, max(v.business_date) as latest, max(d.month) as month
           from depreciation_entries d join vouchers v on v.id = d.voucher_id where d.asset_id = %s""",
        (asset["id"],),
    )


def depreciate(ctx, body):
    asset = ctx.row("assets", body.asset_id)
    current = accumulated(ctx, asset)
    previous = current["month"] or asset["acquired_on"].replace(day=1)
    month = body.business_date.replace(day=1)
    elapsed = (month.year - previous.year) * 12 + month.month - previous.month
    ctx.require(not asset["disposed_on"] and elapsed == 1, "next_depreciation_month_required")
    cycles = (month.year - asset["acquired_on"].year) * 12 + month.month - asset["acquired_on"].month
    target = (asset["cost"] * min(cycles, asset["useful_months"]) / asset["useful_months"]).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP,
    )
    amount = target - current["total"]
    ctx.require(amount > 0, "no_depreciation_due")
    voucher = journal(ctx, body.business_date, asset["project_code"], f"Depreciate {asset['code']}", [
        Line(account_code="DEPR_EXP", debit=amount), Line(account_code="ACC_DEPR", credit=amount),
    ], source="asset_depreciation")
    return ctx.insert("depreciation_entries", asset_id=asset["id"], month=month, amount=amount,
                      voucher_id=voucher["id"])


def dispose(ctx, body):
    asset = ctx.row("assets", body.asset_id)
    dep = accumulated(ctx, asset)
    ctx.require(not asset["disposed_on"] and body.business_date >= (dep["latest"] or asset["acquired_on"]),
                "asset_not_disposable")
    carrying = asset["cost"] - dep["total"]
    difference = body.proceeds - carrying
    values = [("CASH", body.proceeds), ("ACC_DEPR", dep["total"]), ("ASSETS", -asset["cost"]),
              ("ASSET_GAIN" if difference > 0 else "ASSET_LOSS", -difference)]
    voucher = journal(ctx, body.business_date, asset["project_code"], f"Dispose {asset['code']}", [
        Line(account_code=code, debit=max(ZERO, amount), credit=max(ZERO, -amount))
        for code, amount in values if amount
    ], source="asset_disposal")
    ctx.execute("update assets set disposed_on = %s where id = %s", (body.business_date, asset["id"]))
    ctx.insert("asset_disposals", asset_id=asset["id"], proceeds=body.proceeds, voucher_id=voucher["id"])
    return voucher
