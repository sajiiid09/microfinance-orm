from datetime import date
from decimal import Decimal
from uuid import uuid4

from test_workspace import stack

from mf_orm.seed import DEMO_PASSWORD


def test_reconciled_day_consolidation_and_specialists(stack):
    api, auth = stack
    headers = {}
    mir, sav = "BR-MIR", "BR-SAV"
    suffix = uuid4().hex[:10]

    def call(method, path, alias, **kwargs):
        if alias not in headers:
            token = auth.post("/token", params={"grant_type": "password"}, json={
                "email": f"{alias}@mf-orm.example", "password": DEMO_PASSWORD,
            })
            token.raise_for_status()
            headers[alias] = {"Authorization": f"Bearer {token.json()['access_token']}"}
        request_headers = headers[alias].copy()
        if method == "POST":
            request_headers["Idempotency-Key"] = kwargs.pop("key", str(uuid4()))
        return api.request(method, f"/api/v1/{path}", headers=request_headers, **kwargs)

    def command(action, alias="admin", office=mir, status=200, key=None, **payload):
        kwargs = {"key": key} if key else {}
        response = call("POST", f"commands/{action}", alias, json={"office": office, **payload}, **kwargs)
        assert response.status_code == status, response.text
        return response.json()

    def read(path="", alias="admin", office=mir):
        response = call("GET", f"operations/{office}{path}", alias)
        assert response.status_code == 200, response.text
        return response.json()

    closed = {row["month"] for office in (mir, sav) for row in read(office=office)["periods"]}
    year = next(value for value in range(2050, 2150) if f"{value}-01-01" not in closed)
    day, next_month, maturity = (date(year, month, 10).isoformat() for month in (1, 2, 7))
    scope = read()
    group_id = next(row["id"] for row in scope["groups"] if row["name"] == "Mirpur Demo Samity")
    officer_id = scope["officers"][0]["user_id"]
    member = command("enroll", "credit", group_id=group_id, name=f"Branch test {suffix}", joined_on=day)
    project = command("create-project", code=f"P{suffix}", name="Synthetic branch project")["code"]
    mapped = command("create-project", code=f"C{suffix}", name="Synthetic rollup project")["code"]

    def open_savings(product_code, **extra):
        return command("open-savings", "credit", member_id=member["id"], product_code=product_code,
                       project_code=project, business_date=day, **extra)["id"]

    ordinary = open_savings("ORD")
    special = open_savings("FIXED", nominee="Synthetic nominee")
    for identity, amount in ((ordinary, "200"), (special, "120")):
        payload = {"savings_id": identity, "business_date": day, "amount": amount}
        key = str(uuid4())
        assert command("deposit-savings", "cashier", key=key, **payload) == command(
            "deposit-savings", "cashier", key=key, **payload,
        )
    command("withdraw-savings", "cashier", savings_id=ordinary, business_date=day, amount="25")
    command("adjust-savings", savings_id=ordinary, business_date=day, amount="10",
            direction="increase", reason="Synthetic adjustment")
    command("refund-savings", "cashier", status=409, savings_id=special, business_date=day)

    proposal = command("propose-loan", "credit", member_id=member["id"], product_code="WEEKLY",
                       project_code=project, principal="100")
    loan_id = proposal["id"]
    command("approve-loan", "supervisor", loan_id=loan_id)
    command("disburse-loan", "cashier", loan_id=loan_id, business_date=day)
    command("repay-loan", "cashier", loan_id=loan_id, business_date=day, amount="110")
    target = command("set-officer-target", "supervisor", officer_id=officer_id, project_code=project,
                     target="100", rate="50", business_date=day)
    assert command("close-day", status=409, business_date=day)["detail"] == "unreconciled_collections"
    for category, amount in (("savings", "319"), ("loan", "110"), ("savings", "320")):
        command("record-handover", "cashier", group_id=group_id, officer_id=officer_id,
                category=category, received=amount, business_date=day, reason="Count and verify")
    sheet = read(f"/collection-sheet?day={day}")
    assert len(sheet["handover_history"]) == 3 and all(row["reconciled"] for row in sheet["collection_sheet"])

    policy = command("open-policy", "specialist", member_id=member["id"], product_code="HEALTH",
                     project_code=project, business_date=day)
    command("file-claim", "specialist", status=409, policy_id=policy["id"], business_date=day,
            amount="60", reason="No premium yet")
    command("collect-premium", "cashier", policy_id=policy["id"], business_date=day)
    claim = command("file-claim", "specialist", policy_id=policy["id"], business_date=day,
                    amount="60", reason="Synthetic claim")
    command("approve-claim", "supervisor", claim_id=claim["id"])
    command("pay-claim", "cashier", claim_id=claim["id"], business_date=day)
    asset = command("acquire-asset", code=f"A{suffix}", name="Synthetic equipment", location="Mirpur office",
                    useful_months=12, project_code=project, cost="120", business_date=day)
    payroll = command("prepare-payroll", "specialist", employee_id=officer_id, project_code=project,
                      gross="200", deductions="20", business_date=day)
    command("approve-payroll", "supervisor", payroll_id=payroll["id"])
    command("pay-payroll", "cashier", payroll_id=payroll["id"], business_date=day)

    assert command("close-day", business_date=day)["collection_total"] == "430.00"
    assert command("deposit-savings", status=409, savings_id=ordinary, business_date=day, amount="1")["detail"] == "day_closed"
    command("map-project", project_code=project, consolidated_code=mapped)
    command("close-period", business_date=day)
    command("submit-branch", business_date=day)
    command("receive-branch", "regional", business_date=day)
    command("review-branch", "head", business_date=day)

    voucher = command("draft-voucher", "accountant", office=sav, project_code=project,
                      business_date=day, memo="Synthetic Savar opening", lines=[
                          {"account_code": "CASH", "debit": "25"},
                          {"account_code": "CAPITAL", "credit": "25"},
                      ])
    command("approve-voucher", office=sav, voucher_id=voucher["id"])
    command("post-voucher", "accountant", office=sav, voucher_id=voucher["id"])
    command("map-project", office=sav, project_code=project, consolidated_code=mapped)
    command("close-period", office=sav, business_date=day)
    command("submit-branch", "accountant", office=sav, business_date=day)
    command("receive-branch", "regional", office=sav, business_date=day)
    command("review-branch", "head", office=sav, business_date=day)

    summary = read(f"/consolidation?day={day}", alias="head")
    assert {row["status"] for row in summary["branches"]} == {"reviewed"}
    snapshots = [row for row in summary["snapshots"] if row["project_code"] == mapped]
    assert {row["office_code"] for row in snapshots} == {mir, sav}
    for office in (mir, sav):
        journal = [row for row in read(f"/ledger?through={day}", office=office)["entries"]
                   if row["project_code"] == project]
        branch = [row for row in snapshots if row["office_code"] == office]
        for side in ("debit", "credit"):
            assert sum(Decimal(row[side]) for row in branch) == sum(Decimal(row[side]) for row in journal)
    consolidated = [row for row in summary["consolidated"] if row["project_code"] == mapped]
    assert sum(Decimal(row["debit"]) for row in consolidated) == sum(Decimal(row["credit"]) for row in consolidated)
    totals = {row["account_code"]: Decimal(row["debit"]) - Decimal(row["credit"]) for row in consolidated}
    assert totals["INS_CLAIM"] == Decimal("60")
    assert totals["SALARY_EXP"] == Decimal("200")
    assert totals["PAYROLL_PAY"] == Decimal("-20")
    assert totals["ASSETS"] == Decimal("120")

    command("credit-savings-interest", savings_id=ordinary, business_date=next_month)
    command("credit-savings-interest", status=409, savings_id=ordinary, business_date=next_month)
    command("refund-savings", "cashier", savings_id=special, business_date=maturity)
    balance = {row["id"]: row["balance"] for row in read()["savings_accounts"]}
    assert balance[ordinary] == "185.93" and balance[special] == "0.00"
    assert command("depreciate-asset", asset_id=asset["id"], business_date=next_month)["amount"] == "10.00"
    command("dispose-asset", asset_id=asset["id"], business_date=next_month, proceeds="100")
    command("pay-incentive", target_id=target["id"], business_date=next_month)
    ledger = read(f"/ledger?through={next_month}")["entries"]
    entries = {row["account_code"]: row for row in ledger if row["project_code"] == project
               and row["account_code"] in {"DEPR_EXP", "ASSET_LOSS", "INCENTIVE_EXP"}}
    assert entries["DEPR_EXP"]["debit"] == "10.00" and entries["ASSET_LOSS"]["debit"] == "10.00"
    assert entries["INCENTIVE_EXP"]["debit"] == "5.00"
