"""Build or reset the dedicated presentation database on local ports 56321/56322."""

import argparse
import asyncio
import re
import shutil
import subprocess
from uuid import NAMESPACE_URL, uuid5

import httpx
from dotenv import dotenv_values, load_dotenv

from .main import app
from .seed import DEMO_PASSWORD, ROOT, seed

WORKDIR = ROOT / ".demo-stack"
PROJECT = "mf-orm-presentation"
EXCLUDE = "realtime,storage-api,imgproxy,postgrest,postgres-meta,studio,edge-runtime,logflare,vector,supavisor"
DAY = "2026-02-14"


def cli(*args):
    subprocess.run(["supabase", *args], cwd=WORKDIR, check=True, capture_output=True, text=True)


def configure(reset):
    if WORKDIR.is_symlink() or (WORKDIR / "supabase").is_symlink():
        raise RuntimeError("Presentation directory must not be a symlink")
    destination = WORKDIR / "supabase"
    marker = WORKDIR / ".mf-orm-presentation"
    if destination.exists() and (not marker.is_file() or marker.read_text() != PROJECT):
        raise RuntimeError("Refusing to use an unmarked presentation directory")
    destination.mkdir(parents=True, exist_ok=True)
    config = (ROOT / "supabase/config.toml").read_text().replace('project_id = "mf-orm"', f'project_id = "{PROJECT}"')
    config = re.sub(r"\b5532(\d)\b", r"5632\1", config).replace("inspector_port = 8083", "inspector_port = 8183")
    config = config.replace("127.0.0.1:5173", "127.0.0.1:5174")
    (destination / "config.toml").write_text(config)
    shutil.copytree(ROOT / "supabase/migrations", destination / "migrations", dirs_exist_ok=True)
    marker.write_text(PROJECT)
    cli("start", "-x", EXCLUDE)
    if reset:
        cli("db", "reset", "--local")
    else:
        cli("migration", "up")


async def fixtures():
    load_dotenv(WORKDIR / "backend/.env", override=True)
    browser = dotenv_values(WORKDIR / "frontend/.env.local")
    headers = {}
    async with httpx.AsyncClient(
        base_url=f"{browser['VITE_SUPABASE_URL']}/auth/v1",
        headers={"apikey": browser["VITE_SUPABASE_PUBLISHABLE_KEY"]}, timeout=10,
    ) as auth, httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://mf-orm.local",
    ) as api:
        async def request(alias, method, path, request_key="", **payload):
            if alias not in headers:
                token = await auth.post("/token?grant_type=password", json={
                    "email": f"{alias}@mf-orm.example", "password": DEMO_PASSWORD,
                })
                token.raise_for_status()
                headers[alias] = {"Authorization": f"Bearer {token.json()['access_token']}"}
            request_headers = headers[alias].copy()
            if method == "POST":
                request_headers["Idempotency-Key"] = str(uuid5(NAMESPACE_URL, f"mf-orm-demo:{request_key}"))
            result = await api.request(method, f"/api/v1/{path}", headers=request_headers,
                                       json=payload if method == "POST" else None)
            if not result.is_success:
                raise RuntimeError(f"Fixture {request_key or path}: {result.status_code} {result.text}")
            return result.json()

        async def command(fixture_key, action, alias="admin", office="BR-MIR", **payload):
            return await request(alias, "POST", f"commands/{action}", fixture_key, office=office, **payload)

        for office, alias, name in (
            ("BR-MIR", "credit", "Nila Demo"),
            ("BR-SAV", "savar-credit", "Jamal Demo"),
        ):
            branch = await request("admin", "GET", f"operations/{office}")
            group_name = "Mirpur Demo Samity" if office == "BR-MIR" else "Savar Demo Samity"
            group_id = next(row["id"] for row in branch["groups"] if row["name"] == group_name and row["active"])
            officer_id = branch["officers"][0]["user_id"]
            await command(f"{office}-assignment", "assign-officer", office=office,
                          group_id=group_id, officer_id=officer_id)
            member = await command(f"{office}-member", "enroll", alias, office, group_id=group_id,
                                   name=name, joined_on=DAY)
            await command(f"{office}-passbook", "issue-passbook", alias, office,
                          member_id=member["id"], number=f"{office}-001", issued_on=DAY)
            loan = await command(f"{office}-loan", "propose-loan", alias, office, member_id=member["id"],
                                 product_code="WEEKLY", project_code="DEMO", principal="1000")
            await command(f"{office}-approve", "approve-loan", loan_id=loan["id"], office=office)
            await command(f"{office}-fund", "disburse-loan", office=office, loan_id=loan["id"], business_date=DAY)
            await command(f"{office}-wallet", "simulate-wallet", office=office, loan_id=loan["id"],
                          business_date=DAY, amount="300", outcome="confirmed", reference=f"{office}-W01")
            savings = await command(f"{office}-savings", "open-savings", alias, office,
                                    member_id=member["id"], product_code="ORD", project_code="DEMO",
                                    business_date=DAY)
            await command(f"{office}-deposit", "deposit-savings", office=office, savings_id=savings["id"],
                          amount="200", business_date=DAY)
            for category, received in (("loan", "300"), ("savings", "200")):
                await command(f"{office}-{category}-handover", "record-handover", office=office,
                              group_id=group_id, officer_id=officer_id, category=category,
                              received=received, business_date=DAY, reason="Presentation cash count")
            if office == "BR-MIR":
                rows = await command("member-import", "import-members", "supervisor",
                                     content=f"name,group_id,joined_on\nMina Imported,{group_id},{DAY}\nInvalid,wrong,date")
                assert [row["status"] for row in rows["rows"]] == ["applied", "rejected"]
                await command("officer-target", "set-officer-target", "supervisor", officer_id=officer_id,
                              project_code="DEMO", business_date=DAY, target="200", rate="10")
                policy = await command("policy", "open-policy", "specialist", member_id=member["id"],
                                       business_date=DAY, product_code="HEALTH", project_code="DEMO")
                await command("premium", "collect-premium", "cashier", policy_id=policy["id"], business_date=DAY)
                claim = await command("claim", "file-claim", "specialist", policy_id=policy["id"],
                                      business_date=DAY, amount="60", reason="Synthetic covered claim")
                await command("claim-review", "approve-claim", "supervisor", claim_id=claim["id"])
                await command("claim-pay", "pay-claim", "cashier", claim_id=claim["id"], business_date=DAY)
                await command("asset-acquire", "acquire-asset", code="DEMO-DESK", name="Branch desk",
                              location="Mirpur office", cost="1200", useful_months=12,
                              business_date=DAY, project_code="DEMO")
                payroll = await command("salary", "prepare-payroll", "specialist", employee_id=officer_id,
                                        gross="500", deductions="50", project_code="DEMO", business_date=DAY)
                await command("salary-approve", "approve-payroll", "supervisor", payroll_id=payroll["id"])
                await command("salary-pay", "pay-payroll", "cashier", payroll_id=payroll["id"], business_date=DAY)
            await command(f"{office}-close-day", "close-day", office=office, business_date=DAY)
            await command(f"{office}-close-month", "close-period", office=office, business_date=DAY)
            await command(f"{office}-submit", "submit-branch", office=office, business_date=DAY)
            await command(f"{office}-receive", "receive-branch", "regional", office, business_date=DAY)
            await command(f"{office}-review", "review-branch", "head", office, business_date=DAY)

        mirpur = await request("admin", "GET", "operations/BR-MIR")
        target_id = next(row["id"] for row in mirpur["officer_targets"]
                         if row["month"] == DAY[:7] + "-01")
        await command("incentive", "pay-incentive", business_date="2026-03-01", target_id=target_id)
        asset_id = next(row["id"] for row in mirpur["assets"] if row["code"] == "DEMO-DESK")
        await command("asset-depreciate", "depreciate-asset", business_date="2026-03-01", asset_id=asset_id)
        result = await request("head", "GET", f"operations/BR-MIR/consolidation?day={DAY}")
        if len(result["branches"]) != 2 or any(row["status"] != "reviewed" for row in result["branches"]):
            raise RuntimeError("Presentation fixture failed the two-branch review check")
        for office in ("BR-MIR", "BR-SAV"):
            result = await request("head", "GET", f"operations/{office}/collection-sheet?day={DAY}")
            if len(result["collection_sheet"]) != 2 or not all(row["reconciled"] for row in result["collection_sheet"]):
                raise RuntimeError(f"Presentation fixture failed the {office} reconciliation check")
        print(f"Two reviewed branches and reconciled collections verified for {DAY}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "reset"))
    parser.add_argument("--confirm")
    args = parser.parse_args()
    if args.action == "reset" and args.confirm != PROJECT:
        parser.error(f"reset requires --confirm {PROJECT}")
    try:
        configure(args.action == "reset")
    except subprocess.CalledProcessError as error:
        # Supabase CLI output can include credentials. Print the operation only.
        raise SystemExit(f"Presentation Supabase command failed: {' '.join(error.cmd)}") from error
    seed(WORKDIR, WORKDIR)
    asyncio.run(fixtures())


if __name__ == "__main__":
    main()
