"""Migrate and seed a remote hosted Supabase demo project (for Vercel / hosted demos)."""

import argparse
import asyncio
import os
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import httpx
import psycopg
from dotenv import load_dotenv

from .identity import settings
from .main import app
from .seed import DEMO_PASSWORD, OFFICES, PERSONAS, ROOT

MIGRATIONS_DIR = ROOT / "supabase/migrations"
DAY = "2026-02-14"


def apply_migrations(db_url: str) -> None:
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    with psycopg.connect(db_url, autocommit=True, prepare_threshold=None) as conn:
        has_schema = conn.execute(
            "select 1 from information_schema.schemata where schema_name = 'mf_orm'"
        ).fetchone()
        if has_schema:
            conn.execute(
                """
                create table if not exists mf_orm._applied_migrations (
                    filename text primary key,
                    applied_at timestamptz not null default now()
                )
                """
            )
            applied = {
                row[0]
                for row in conn.execute("select filename from mf_orm._applied_migrations").fetchall()
            }
            # If schema was previously pushed via `supabase db push`, skip already-present migrations.
            if not applied and conn.execute(
                "select 1 from information_schema.tables where table_schema = 'mf_orm' and table_name = 'recovery_history'"
            ).fetchone():
                print("Schema mf_orm already fully migrated; skipping SQL migrations.")
                return
        else:
            applied = set()

        for path in files:
            if path.name in applied:
                continue
            print(f"Applying migration {path.name}...")
            with conn.transaction():
                conn.execute(path.read_text())
                conn.execute(
                    """
                    create table if not exists mf_orm._applied_migrations (
                        filename text primary key,
                        applied_at timestamptz not null default now()
                    )
                    """
                )
                conn.execute(
                    "insert into mf_orm._applied_migrations (filename) values (%s) on conflict do nothing",
                    (path.name,),
                )


def seed_base(supabase_url: str, service_role_key: str, db_url: str) -> None:
    auth_base = f"{supabase_url.rstrip('/')}/auth/v1"
    with httpx.Client(
        base_url=auth_base,
        headers={"apikey": service_role_key, "Authorization": f"Bearer {service_role_key}"},
        timeout=20,
    ) as auth, psycopg.connect(db_url, autocommit=True, prepare_threshold=None) as database:
        for alias, *_ in PERSONAS:
            email = f"{alias}@mf-orm.example"
            if database.execute("select 1 from auth.users where email = %s", (email,)).fetchone():
                continue
            response = auth.post(
                "/admin/users",
                json={"email": email, "password": DEMO_PASSWORD, "email_confirm": True},
            )
            response.raise_for_status()

        with database.transaction():
            with database.cursor() as cursor:
                cursor.executemany(
                    """
                    insert into mf_orm.offices values (%s, %s, %s, %s, %s)
                    on conflict (code) do update set name_en = excluded.name_en,
                        name_bn = excluded.name_bn, kind = excluded.kind,
                        parent_code = excluded.parent_code
                    """,
                    OFFICES,
                )
                cursor.executemany(
                    """
                    insert into mf_orm.staff (user_id, display_name, role, office_code)
                    select id, %s, %s, %s from auth.users where email = %s
                    on conflict (user_id) do update set display_name = excluded.display_name,
                        role = excluded.role, office_code = excluded.office_code, active = true
                    """,
                    [
                        (name, role, office, f"{alias}@mf-orm.example")
                        for alias, name, role, office in PERSONAS
                    ],
                )

            database.execute(
                """
                insert into mf_orm.accounts (code, name, kind) values
                    ('CASH', 'Cash on hand', 'asset'),
                    ('LOAN', 'Loan principal receivable', 'asset'),
                    ('INTEREST', 'Loan interest income', 'income'),
                    ('LOSS', 'Loan loss expense', 'expense'),
                    ('CAPITAL', 'Demo opening capital', 'equity'),
                    ('SAVINGS', 'Ordinary savings liability', 'liability'),
                    ('SPECIAL_SAV', 'Special savings liability', 'liability'),
                    ('SAV_INT_EXP', 'Savings interest expense', 'expense'),
                    ('SAV_ADJUST', 'Savings adjustments', 'expense'),
                    ('INS_PREMIUM', 'Insurance premium income', 'income'),
                    ('INS_CLAIM', 'Insurance claim expense', 'expense'),
                    ('ASSETS', 'Fixed assets at cost', 'asset'),
                    ('ACC_DEPR', 'Accumulated depreciation', 'asset'),
                    ('DEPR_EXP', 'Depreciation expense', 'expense'),
                    ('ASSET_GAIN', 'Asset disposal gain', 'income'),
                    ('ASSET_LOSS', 'Asset disposal loss', 'expense'),
                    ('SALARY_EXP', 'Salary expense', 'expense'),
                    ('PAYROLL_PAY', 'Payroll deductions payable', 'liability'),
                    ('INCENTIVE_EXP', 'Officer incentive expense', 'expense')
                on conflict do nothing
                """
            )
            database.execute(
                "insert into mf_orm.projects (code, name) values ('DEMO', 'Demo microfinance') on conflict do nothing"
            )
            database.execute(
                "insert into mf_orm.loan_products (code, name, rate, installments) values ('WEEKLY', 'Demo weekly loan', 10, 4) on conflict do nothing"
            )
            database.execute(
                """
                insert into mf_orm.field_groups (office_code, name, meeting_day)
                values ('BR-MIR', 'Mirpur Demo Samity', 1), ('BR-SAV', 'Savar Demo Samity', 2)
                on conflict do nothing
                """
            )
            database.execute(
                """
                insert into mf_orm.savings_products (code, name, kind, rate, term_months) values
                    ('ORD', 'Demo ordinary savings', 'ordinary', 6, 0),
                    ('FIXED', 'Demo special deposit', 'special', 12, 6)
                on conflict do nothing
                """
            )
            database.execute(
                "insert into mf_orm.insurance_products (code, name, premium, benefit_limit) values ('HEALTH', 'Demo health cover', 50, 1500) on conflict do nothing"
            )
    print("Remote demo workspaces seeded for nine staff accounts.")


async def load_fixtures(supabase_url: str, publishable_key: str, db_url: str) -> None:
    os.environ["MF_ORM_DATABASE_URL"] = db_url
    os.environ["MF_ORM_AUTH_ISSUER"] = f"{supabase_url.rstrip('/')}/auth/v1"
    os.environ["MF_ORM_SIMULATION_ENABLED"] = "1"
    os.environ["MF_ORM_ENV"] = "demo"
    os.environ.pop("MF_ORM_LOCAL_JWT_SECRET", None)
    settings.cache_clear()

    headers: dict[str, dict[str, str]] = {}
    async with httpx.AsyncClient(
        base_url=f"{supabase_url.rstrip('/')}/auth/v1",
        headers={"apikey": publishable_key},
        timeout=20,
    ) as auth, httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://mf-orm.local",
    ) as api:

        async def request(alias, method, path, request_key="", **payload):
            if alias not in headers:
                token = await auth.post(
                    "/token?grant_type=password",
                    json={"email": f"{alias}@mf-orm.example", "password": DEMO_PASSWORD},
                )
                token.raise_for_status()
                headers[alias] = {"Authorization": f"Bearer {token.json()['access_token']}"}
            request_headers = headers[alias].copy()
            if method == "POST":
                request_headers["Idempotency-Key"] = str(
                    uuid5(NAMESPACE_URL, f"mf-orm-demo:{request_key}")
                )
            result = await api.request(
                method,
                f"/api/v1/{path}",
                headers=request_headers,
                json=payload if method == "POST" else None,
            )
            if not result.is_success:
                raise RuntimeError(f"Fixture {request_key or path}: {result.status_code} {result.text}")
            return result.json()

        async def command(fixture_key, action, alias="admin", office="BR-MIR", **payload):
            return await request(
                alias, "POST", f"commands/{action}", fixture_key, office=office, **payload
            )

        for office, alias, name in (
            ("BR-MIR", "credit", "Nila Demo"),
            ("BR-SAV", "savar-credit", "Jamal Demo"),
        ):
            branch = await request("admin", "GET", f"operations/{office}")
            group_name = "Mirpur Demo Samity" if office == "BR-MIR" else "Savar Demo Samity"
            group_id = next(
                row["id"] for row in branch["groups"] if row["name"] == group_name and row["active"]
            )
            officer_id = branch["officers"][0]["user_id"]
            await command(
                f"{office}-assignment", "assign-officer", office=office,
                group_id=group_id, officer_id=officer_id,
            )
            member = await command(
                f"{office}-member", "enroll", alias, office,
                group_id=group_id, name=name, joined_on=DAY,
            )
            await command(
                f"{office}-passbook", "issue-passbook", alias, office,
                member_id=member["id"], number=f"{office}-001", issued_on=DAY,
            )
            loan = await command(
                f"{office}-loan", "propose-loan", alias, office,
                member_id=member["id"], product_code="WEEKLY", project_code="DEMO", principal="1000",
            )
            await command(f"{office}-approve", "approve-loan", loan_id=loan["id"], office=office)
            await command(
                f"{office}-fund", "disburse-loan", office=office, loan_id=loan["id"], business_date=DAY
            )
            await command(
                f"{office}-wallet", "simulate-wallet", office=office, loan_id=loan["id"],
                business_date=DAY, amount="300", outcome="confirmed", reference=f"{office}-W01",
            )
            savings = await command(
                f"{office}-savings", "open-savings", alias, office,
                member_id=member["id"], product_code="ORD", project_code="DEMO", business_date=DAY,
            )
            await command(
                f"{office}-deposit", "deposit-savings", office=office,
                savings_id=savings["id"], amount="200", business_date=DAY,
            )
            for category, received in (("loan", "300"), ("savings", "200")):
                await command(
                    f"{office}-{category}-handover", "record-handover", office=office,
                    group_id=group_id, officer_id=officer_id, category=category,
                    received=received, business_date=DAY, reason="Presentation cash count",
                )
            if office == "BR-MIR":
                rows = await command(
                    "member-import", "import-members", "supervisor",
                    content=f"name,group_id,joined_on\nMina Imported,{group_id},{DAY}\nInvalid,wrong,date",
                )
                assert [row["status"] for row in rows["rows"]] == ["applied", "rejected"]
                await command(
                    "officer-target", "set-officer-target", "supervisor",
                    officer_id=officer_id, project_code="DEMO", business_date=DAY, target="200", rate="10",
                )
                policy = await command(
                    "policy", "open-policy", "specialist",
                    member_id=member["id"], business_date=DAY, product_code="HEALTH", project_code="DEMO",
                )
                await command("premium", "collect-premium", "cashier", policy_id=policy["id"], business_date=DAY)
                claim = await command(
                    "claim", "file-claim", "specialist",
                    policy_id=policy["id"], business_date=DAY, amount="60", reason="Synthetic covered claim",
                )
                await command("claim-review", "approve-claim", "supervisor", claim_id=claim["id"])
                await command("claim-pay", "pay-claim", "cashier", claim_id=claim["id"], business_date=DAY)
                await command(
                    "asset-acquire", "acquire-asset", code="DEMO-DESK", name="Branch desk",
                    location="Mirpur office", cost="1200", useful_months=12,
                    business_date=DAY, project_code="DEMO",
                )
                payroll = await command(
                    "salary", "prepare-payroll", "specialist",
                    employee_id=officer_id, gross="500", deductions="50", project_code="DEMO", business_date=DAY,
                )
                await command("salary-approve", "approve-payroll", "supervisor", payroll_id=payroll["id"])
                await command("salary-pay", "pay-payroll", "cashier", payroll_id=payroll["id"], business_date=DAY)
            await command(f"{office}-close-day", "close-day", office=office, business_date=DAY)
            await command(f"{office}-close-month", "close-period", office=office, business_date=DAY)
            await command(f"{office}-submit", "submit-branch", office=office, business_date=DAY)
            await command(f"{office}-receive", "receive-branch", "regional", office, business_date=DAY)
            await command(f"{office}-review", "review-branch", "head", office, business_date=DAY)

        mirpur = await request("admin", "GET", "operations/BR-MIR")
        target_id = next(row["id"] for row in mirpur["officer_targets"] if row["month"] == DAY[:7] + "-01")
        await command("incentive", "pay-incentive", business_date="2026-03-01", target_id=target_id)
        asset_id = next(row["id"] for row in mirpur["assets"] if row["code"] == "DEMO-DESK")
        await command("asset-depreciate", "depreciate-asset", business_date="2026-03-01", asset_id=asset_id)
        print(f"Presentation fixtures verified on remote Supabase for {DAY}.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, help="Optional .env file with SUPABASE_* variables")
    parser.add_argument("--skip-migrations", action="store_true")
    parser.add_argument("--fixtures", action="store_true", help="Also load the two-branch presentation scenario")
    args = parser.parse_args()
    if args.env_file:
        load_dotenv(args.env_file, override=True)

    supabase_url = os.environ["SUPABASE_URL"].rstrip("/")
    service_role_key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    db_url = os.environ["SUPABASE_DB_URL"]
    publishable_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY") or os.environ.get("SUPABASE_ANON_KEY")

    if not args.skip_migrations:
        apply_migrations(db_url)
    seed_base(supabase_url, service_role_key, db_url)
    if args.fixtures:
        if not publishable_key:
            raise SystemExit("SUPABASE_PUBLISHABLE_KEY (or SUPABASE_ANON_KEY) is required for --fixtures")
        asyncio.run(load_fixtures(supabase_url, publishable_key, db_url))


if __name__ == "__main__":
    main()
