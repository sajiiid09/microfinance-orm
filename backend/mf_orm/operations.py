from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import partial
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from . import accounting as a
from . import field as f
from . import lending as l
from .identity import Settings, Workspace, load_workspace, settings, staff_id

router = APIRouter(prefix="/api/v1", tags=["operations"])

MANAGERS = {"regional_manager", "head_office", "administrator"}
SUPERVISORS = MANAGERS | {"supervisor"}
FIELD_WRITERS = SUPERVISORS | {"credit_officer"}
FINANCE = MANAGERS | {"accountant"}
CASHIERS = FINANCE | {"cashier"}
LOAN_READERS = FIELD_WRITERS | CASHIERS

COMMANDS = {
    "create-group": (f.Group, f.create_group, FIELD_WRITERS),
    "assign-officer": (f.Assignment, f.assign, SUPERVISORS),
    "enroll": (f.Enrollment, f.enroll, FIELD_WRITERS),
    "issue-passbook": (f.Passbook, f.issue, FIELD_WRITERS),
    "add-holiday": (f.Holiday, f.holiday, SUPERVISORS),
    "transfer-group": (f.GroupTransfer, f.transfer_group, MANAGERS),
    "transfer-member": (f.Transfer, f.transfer, MANAGERS),
    "deactivate-member": (f.MemberCommand, partial(f.set_active, active=False), SUPERVISORS),
    "readmit-member": (f.MemberCommand, partial(f.set_active, active=True), SUPERVISORS),
    "create-account": (a.Account, a.add_account, MANAGERS),
    "create-project": (a.Project, a.add_project, MANAGERS),
    "draft-voucher": (a.Voucher, a.draft, FINANCE),
    "approve-voucher": (a.VoucherAction, partial(a.advance, action="approve"), SUPERVISORS),
    "post-voucher": (a.VoucherAction, partial(a.advance, action="post"), FINANCE),
    "reverse-voucher": (a.Reversal, a.reverse_manual, FINANCE),
    "close-period": (a.Dated, a.close, MANAGERS),
    "create-product": (l.Product, l.product, MANAGERS),
    "propose-loan": (l.Proposal, l.propose, FIELD_WRITERS),
    "approve-loan": (l.LoanAction, partial(l.decide, status="approved"), SUPERVISORS),
    "reject-loan": (l.LoanAction, partial(l.decide, status="rejected"), SUPERVISORS),
    "disburse-loan": (l.LoanDated, l.disburse, CASHIERS),
    "repay-loan": (l.Amount, partial(l.service, action="repayment"), CASHIERS),
    "waive-loan": (l.Amount, partial(l.service, action="waiver"), MANAGERS),
    "write-off-loan": (l.LoanDated, partial(l.service, action="write_off"), MANAGERS),
    "correct-loan": (l.Correction, l.correct, FINANCE),
}


def encode(data):
    return jsonable_encoder(data, custom_encoder={Decimal: str})


@dataclass
class Context:
    connection: psycopg.Connection
    actor: UUID
    workspace: Workspace
    office: str

    def scope(self, office):
        if not any(row.code == office and row.kind == "branch" for row in self.workspace.offices):
            raise HTTPException(403, "branch_access_required")

    def require(self, condition, reason):
        if not condition:
            raise HTTPException(409, reason)

    def role(self, roles):
        if self.workspace.role not in roles:
            raise HTTPException(403, "role_access_required")

    def execute(self, query, values=()):
        return self.connection.execute(query, values)

    def one(self, query, values=()):
        row = self.execute(query, values).fetchone()
        if row is None:
            raise HTTPException(404, "record_not_found")
        return row

    def row(self, table, identity):
        # Row lock protects member state across branch transfers and originating-office corrections.
        lock = sql.SQL(" for update") if table in {"members", "field_groups"} else sql.SQL("")
        return self.one(sql.SQL("select * from {} where id = %s and office_code = %s{}").format(
            sql.Identifier(table), lock,
        ), (identity, self.office))

    def insert(self, table, **fields):
        return self.one(sql.SQL("insert into {} ({}) values ({}) returning *").format(
            sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, fields)),
            sql.SQL(", ").join(sql.Placeholder() for _ in fields),
        ), tuple(fields.values()))


User = Annotated[UUID, Depends(staff_id)]
Config = Annotated[Settings, Depends(settings)]


def connect(config, read_only=False):
    connection = psycopg.connect(config.database_url, row_factory=dict_row, connect_timeout=5)
    connection.read_only = read_only
    if read_only:
        connection.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
    return connection


def context(connection, user, office):
    workspace = load_workspace(connection, user)
    ctx = Context(connection, user, workspace, office)
    ctx.scope(office)
    ctx.execute("set local search_path = mf_orm, pg_catalog")
    return ctx


@router.post("/commands/{name}")
def command(name: str, payload: dict, user: User, config: Config,
            key: Annotated[UUID, Header(alias="Idempotency-Key")]):
    spec = COMMANDS.get(name)
    if spec is None:
        raise HTTPException(404, "command_not_found")
    model, handler, roles = spec
    try:
        body = model.model_validate(payload, extra="forbid")
    except ValidationError as error:
        raise HTTPException(422, [
            {"field": ".".join(map(str, item["loc"])), "message": item["msg"]}
            for item in error.errors()
        ]) from error
    fingerprint = f"{name}:{body.model_dump_json()}"
    try:
        with connect(config) as connection:
            ctx = context(connection, user, body.office)
            ctx.role(roles)
            offices = {body.office}
            if isinstance(body, (f.Transfer, f.GroupTransfer)):
                ctx.scope(body.destination)
                offices.add(body.destination)
            ctx.execute("select pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"command:{user}:{key}",))
            existing = ctx.execute("select fingerprint, result from commands where actor = %s and key = %s",
                                   (user, key)).fetchone()
            if existing:
                ctx.require(existing["fingerprint"] == fingerprint, "idempotency_conflict")
                return existing["result"]
            for office in sorted(offices):
                ctx.execute("select pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"office:{office}",))
            result = encode(handler(ctx, body))
            ctx.insert("commands", actor=user, key=key, fingerprint=fingerprint, result=Jsonb(result))
            return result
    except psycopg.errors.UniqueViolation as error:
        raise HTTPException(409, "duplicate_record") from error
    except (psycopg.errors.ForeignKeyViolation, psycopg.errors.CheckViolation) as error:
        raise HTTPException(422, "invalid_reference_or_value") from error


@router.get("/operations/{office}")
def operations(office: str, user: User, config: Config):
    with connect(config, read_only=True) as connection:
        ctx = context(connection, user, office)
        role = ctx.workspace.role
        result = {
            "commands": [name for name, (_, _, roles) in COMMANDS.items() if role in roles],
            "groups": ctx.execute("select * from field_groups where office_code = %s order by name", (office,)).fetchall(),
            "members": ctx.execute(
                "select m.*, p.number as passbook from members m left join passbooks p on p.member_id = m.id "
                "where m.office_code = %s order by m.name, m.id", (office,),
            ).fetchall(),
            "officers": ctx.execute(
                "select user_id, display_name from staff where active and role = 'credit_officer' "
                "and office_code = %s order by display_name", (office,),
            ).fetchall(),
            "holidays": ctx.execute("select day, name from field_holidays where office_code = %s order by day", (office,)).fetchall(),
            "transfers": ctx.execute(
                "select t.id, t.member_id, s.office_code as source, d.office_code as destination, "
                "t.reason, t.transferred_at from member_transfers t "
                "join field_groups s on s.id = t.source_group join field_groups d on d.id = t.destination_group "
                "where s.office_code = %s or d.office_code = %s order by t.transferred_at desc", (office, office),
            ).fetchall(),
        }
        result["group_transfers"] = ctx.execute(
            "select t.id, d.name, s.office_code as source, d.office_code as destination, "
            "t.reason, t.transferred_at from group_transfers t "
            "join field_groups s on s.id = t.source_group join field_groups d on d.id = t.destination_group "
            "where s.office_code = %s or d.office_code = %s order by t.transferred_at desc", (office, office),
        ).fetchall()
        if role in MANAGERS:
            result["destination_branches"] = ctx.execute(
                "select code, name_en, name_bn from offices where kind = 'branch' and code <> %s "
                "and parent_code = (select parent_code from offices where code = %s) "
                "and code = any(%s) order by code",
                (office, office, [item.code for item in ctx.workspace.offices]),
            ).fetchall()
            result["destination_groups"] = ctx.execute(
                "select g.id, g.name, g.office_code from field_groups g "
                "join offices o on o.code = g.office_code "
                "where o.parent_code = (select parent_code from offices where code = %s) "
                "and g.office_code <> %s and g.active and g.office_code = any(%s) order by g.office_code, g.name",
                (office, office, [item.code for item in ctx.workspace.offices]),
            ).fetchall()
        if role in FINANCE | SUPERVISORS:
            result["accounts"] = ctx.execute("select * from accounts order by code").fetchall()
            result["vouchers"] = ctx.execute(
                "select id, project_code, business_date, memo, source, status, reverses from vouchers "
                "where office_code = %s order by business_date desc, id", (office,),
            ).fetchall()
            result["periods"] = ctx.execute(
                "select month from closed_periods where office_code = %s order by month desc", (office,),
            ).fetchall()
        if role in LOAN_READERS:
            result["projects"] = ctx.execute("select * from projects order by code").fetchall()
            result["products"] = ctx.execute("select * from loan_products order by code").fetchall()
            result["loans"] = ctx.execute(
                "select l.id, l.member_id, l.product_code, l.project_code, l.status, "
                "l.principal, m.name as member_name from loans l join members m on m.id = l.member_id "
                "where l.office_code = %s order by l.id", (office,),
            ).fetchall()
        if role in FINANCE:
            result["loan_vouchers"] = ctx.execute(
                "select id, business_date, source, memo from vouchers where office_code = %s "
                "and source in ('disbursement','repayment','waiver','write_off') "
                "order by business_date desc, posted_at desc", (office,),
            ).fetchall()
        return encode(result)


@router.get("/operations/{office}/ledger")
def ledger(office: str, user: User, config: Config, through: date | None = None):
    with connect(config, read_only=True) as connection:
        ctx = context(connection, user, office)
        ctx.role(FINANCE | SUPERVISORS)
        return encode(a.ledger(ctx, through))


@router.get("/operations/{office}/loans/{loan_id}")
def loan(office: str, loan_id: UUID, user: User, config: Config):
    with connect(config, read_only=True) as connection:
        ctx = context(connection, user, office)
        ctx.role(LOAN_READERS)
        return encode(l.detail(ctx, loan_id))

@router.get("/operations/{office}/vouchers/{voucher_id}")
def voucher(office: str, voucher_id: UUID, user: User, config: Config):
    with connect(config, read_only=True) as connection:
        ctx = context(connection, user, office)
        ctx.role(FINANCE | SUPERVISORS)
        return encode({
            "voucher": ctx.row("vouchers", voucher_id),
            "lines": ctx.execute("select * from voucher_lines where voucher_id = %s order by position",
                                 (voucher_id,)).fetchall(),
        })
