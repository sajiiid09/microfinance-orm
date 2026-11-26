from .accounting import Dated
from .field import Code, OfficeCommand


class Mapping(OfficeCommand):
    project_code: Code
    consolidated_code: Code


def mapping(ctx, body):
    return ctx.one(
        """insert into branch_project_mappings(office_code, project_code, consolidated_code)
           values (%s, %s, %s) on conflict (office_code, project_code)
           do update set consolidated_code = excluded.consolidated_code returning *""",
        (ctx.office, body.project_code, body.consolidated_code),
    )


def submit(ctx, body):
    month = body.business_date.replace(day=1)
    ctx.one("select month from closed_periods where office_code = %s and month = %s", (ctx.office, month))
    submission = ctx.insert("branch_submissions", office_code=ctx.office, month=month, actor=ctx.actor)
    ctx.execute(
        """
        insert into branch_snapshot_lines (submission_id, project_code, account_code, debit, credit)
        select %s, coalesce(m.consolidated_code, v.project_code), l.account_code, sum(l.debit), sum(l.credit)
        from vouchers v join voucher_lines l on l.voucher_id = v.id
        left join branch_project_mappings m on m.office_code = v.office_code and m.project_code = v.project_code
        where v.office_code = %s and v.status = 'posted'
          and v.business_date >= %s and v.business_date < %s + interval '1 month'
        group by coalesce(m.consolidated_code, v.project_code), l.account_code
        """, (submission["id"], ctx.office, month, month),
    )
    return submission


def transition(ctx, body, stage):
    row = ctx.one("select * from branch_submissions where office_code = %s and month = %s",
                  (ctx.office, body.business_date.replace(day=1)))
    if stage == "receive":
        ctx.require(row["received_at"] is None, "already_received")
        ctx.require(row["actor"] != ctx.actor, "separate_receiver_required")
        return ctx.one("update branch_submissions set received_by = %s, received_at = now() "
                       "where id = %s returning *", (ctx.actor, row["id"]))
    ctx.require(row["received_at"] is not None and row["reviewed_at"] is None, "submission_not_ready")
    ctx.require(row["received_by"] != ctx.actor and row["actor"] != ctx.actor, "separate_reviewer_required")
    return ctx.one("update branch_submissions set reviewed_by = %s, reviewed_at = now() "
                   "where id = %s returning *", (ctx.actor, row["id"]))


def overview(ctx, day):
    offices = [office.code for office in ctx.workspace.offices if office.kind == "branch"]
    month = day.replace(day=1)
    statuses = ctx.execute(
        """
        select o.code, o.name_en, o.name_bn, c.closed_at, s.submitted_at, s.received_at, s.reviewed_at,
            case when s.reviewed_at is not null then 'reviewed' when s.received_at is not null then 'received'
                 when s.submitted_at is not null then 'submitted' when c.closed_at is not null then 'closed'
                 else 'open' end as status
        from offices o left join closed_periods c on c.office_code = o.code and c.month = %s
        left join branch_submissions s on s.office_code = o.code and s.month = %s
        where o.code = any(%s) order by o.code
        """, (month, month, offices),
    ).fetchall()
    lines = ctx.execute(
        """
        select s.office_code, l.project_code, l.account_code, l.debit, l.credit
        from branch_submissions s join branch_snapshot_lines l on l.submission_id = s.id
        where s.office_code = any(%s) and s.month = %s and s.reviewed_at is not null
        order by s.office_code, l.project_code, l.account_code
        """, (offices, month),
    ).fetchall()
    totals = {}
    for row in lines:
        key = (row["project_code"], row["account_code"])
        total = totals.setdefault(key, {"project_code": key[0], "account_code": key[1], "debit": 0, "credit": 0})
        total["debit"] += row["debit"]
        total["credit"] += row["credit"]
    return {"branches": statuses, "snapshots": lines, "consolidated": list(totals.values())}
