from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=24)]


class OfficeCommand(BaseModel):
    office: Code


class Group(OfficeCommand):
    name: Label
    meeting_day: Annotated[int, Field(ge=1, le=7)]


class Assignment(OfficeCommand):
    group_id: UUID
    officer_id: UUID


class Enrollment(OfficeCommand):
    group_id: UUID
    name: Label
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)] = ""
    joined_on: date


class MemberCommand(OfficeCommand):
    member_id: UUID


class Passbook(MemberCommand):
    number: Code
    issued_on: date


class Holiday(OfficeCommand):
    day: date
    name: Label


class Transfer(MemberCommand):
    destination: Code
    group_id: UUID
    reason: Label


class GroupTransfer(OfficeCommand):
    group_id: UUID
    destination: Code
    reason: Label


def active_group(ctx, group_id):
    group = ctx.row("field_groups", group_id)
    ctx.require(group["active"], "inactive_group")
    return group


def create_group(ctx, body):
    return ctx.insert("field_groups", office_code=body.office, name=body.name,
                      meeting_day=body.meeting_day)


def assign(ctx, body):
    active_group(ctx, body.group_id)
    ctx.one("select user_id from staff where active and role = 'credit_officer' "
            "and office_code = %s and user_id = %s", (body.office, body.officer_id))
    ctx.execute("update field_groups set officer_id = %s where id = %s",
                (body.officer_id, body.group_id))
    return {"id": body.group_id}


def enroll(ctx, body):
    active_group(ctx, body.group_id)
    return ctx.insert("members", office_code=body.office, group_id=body.group_id,
                      name=body.name, phone=body.phone, joined_on=body.joined_on)


def issue(ctx, body):
    member = ctx.row("members", body.member_id)
    ctx.require(member["active"] and body.issued_on >= member["joined_on"], "invalid_issue_date")
    return ctx.insert("passbooks", number=body.number, member_id=body.member_id,
                      issued_on=body.issued_on, actor=ctx.actor)


def holiday(ctx, body):
    return ctx.insert("field_holidays", office_code=body.office, day=body.day, name=body.name)


def check_destination(ctx, destination):
    ctx.scope(destination)
    ctx.require(ctx.office != destination, "different_branch_required")
    source = ctx.one("select parent_code from offices where code = %s", (ctx.office,))
    target = ctx.one("select parent_code from offices where code = %s", (destination,))
    ctx.require(source == target, "same_region_required")


def transfer(ctx, body):
    check_destination(ctx, body.destination)
    member = ctx.row("members", body.member_id)
    ctx.require(member["active"], "inactive_member")
    ctx.one("select id from field_groups where id = %s and office_code = %s and active for update",
            (body.group_id, body.destination))
    outstanding = ctx.execute("select 1 from loans where member_id = %s "
                              "and status in ('proposed','approved','active')", (body.member_id,)).fetchone()
    ctx.require(not outstanding, "open_loans_prevent_transfer")
    return move_member(ctx, member, body.destination, body.group_id, body.reason)


def move_member(ctx, member, destination, group_id, reason):
    savings = ctx.execute("select 1 from savings_accounts where member_id = %s and refunded_on is null",
                          (member["id"],)).fetchone()
    ctx.require(not savings, "open_savings_prevent_transfer")
    ctx.execute("update members set office_code = %s, group_id = %s where id = %s",
                (destination, group_id, member["id"]))
    return ctx.insert("member_transfers", member_id=member["id"], source_group=member["group_id"],
                      destination_group=group_id, actor=ctx.actor, reason=reason)



def transfer_group(ctx, body):
    check_destination(ctx, body.destination)
    group = active_group(ctx, body.group_id)
    members = ctx.execute(
        "select * from members where group_id = %s order by id for update", (group["id"],),
    ).fetchall()
    open_loan = ctx.execute(
        "select 1 from loans where member_id = any(%s) and status in ('proposed','approved','active')",
        ([member["id"] for member in members],),
    ).fetchone()
    ctx.require(not open_loan, "open_loans_prevent_transfer")
    destination = ctx.insert("field_groups", office_code=body.destination, name=group["name"],
                             meeting_day=group["meeting_day"])
    for member in members:
        move_member(ctx, member, body.destination, destination["id"], body.reason)
    ctx.execute("update field_groups set active = false where id = %s", (group["id"],))
    return ctx.insert("group_transfers", source_group=group["id"], destination_group=destination["id"],
                      actor=ctx.actor, reason=body.reason)

def set_active(ctx, body, active):
    member = ctx.row("members", body.member_id)
    if not active:
        outstanding = ctx.execute("select 1 from loans where member_id = %s "
                                  "and status in ('proposed','approved','active')", (body.member_id,)).fetchone()
        ctx.require(not outstanding, "open_loans_prevent_deactivation")
    ctx.execute("update members set active = %s where id = %s", (active, member["id"]))
    return {"id": member["id"], "active": active}
