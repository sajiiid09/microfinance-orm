from datetime import date
from decimal import Decimal
from uuid import uuid4

from test_workspace import stack  # Shared local Auth and API clients.
from mf_orm.seed import DEMO_PASSWORD


def test_member_transfer_and_financial_lifecycle(stack):
    api, auth = stack
    office = "BR-MIR"
    suffix = uuid4().hex[:10]
    cached_headers = {}

    def headers(alias):
        if alias not in cached_headers:
            response = auth.post("/token", params={"grant_type": "password"}, json={
                "email": f"{alias}@mf-orm.example", "password": DEMO_PASSWORD,
            })
            response.raise_for_status()
            cached_headers[alias] = {"Authorization": f"Bearer {response.json()['access_token']}"}
        return cached_headers[alias]

    def read(path="", alias="admin", branch=office):
        response = api.get(f"/api/v1/operations/{branch}{path}", headers=headers(alias))
        assert response.status_code == 200, response.text
        return response.json()

    def run(command, alias="admin", expected=200, key=None, branch=office, **data):
        response = api.post(f"/api/v1/commands/{command}", json={"office": branch, **data},
                            headers={**headers(alias), "Idempotency-Key": key or str(uuid4())})
        assert response.status_code == expected, response.text
        return response.json()

    initial = read()
    closed = {row["month"] for row in initial["periods"]}
    business_date = next(
        date(year, month, 1).isoformat() for year in range(2035, 2050)
        for month in range(1, 13) if date(year, month, 1).isoformat() not in closed
    )
    group = run("create-group", "credit", name=f"Synthetic {suffix}", meeting_day=1)
    officer = initial["officers"][0]
    run("assign-officer", group_id=group["id"], officer_id=officer["user_id"])
    run("add-holiday", day=business_date, name=f"Demo holiday {suffix}")
    member = run("enroll", "credit", group_id=group["id"], name=f"Member {suffix}", joined_on=business_date)
    run("issue-passbook", "credit", member_id=member["id"], number=suffix, issued_on=business_date)
    assert next(row for row in read()["members"] if row["id"] == member["id"])["passbook"] == suffix
    run("deactivate-member", member_id=member["id"])
    run("readmit-member", member_id=member["id"])
    response = api.get("/api/v1/operations/BR-SAV", headers=headers("credit"))
    assert response.status_code == 403

    run("create-account", code=f"A{suffix}", name="Test equity", kind="equity")
    run("create-project", code=suffix, name="Test project")
    trial_before = read(f"/ledger?through={business_date}")["trial_balance"]
    voucher_fields = {
        "project_code": suffix, "memo": "Synthetic opening",
        "business_date": business_date,
        "lines": [{"account_code": "CASH", "debit": "1000.00"}, {"account_code": f"A{suffix}", "credit": "1000.00"}],
    }
    unbalanced = {**voucher_fields, "lines": [
        {"account_code": "CASH", "debit": "10.00"}, {"account_code": f"A{suffix}", "credit": "9.99"},
    ]}
    run("draft-voucher", expected=409, **unbalanced)
    key = str(uuid4())
    voucher = run("draft-voucher", key=key, **voucher_fields)
    assert run("draft-voucher", key=key, **voucher_fields) == voucher
    run("draft-voucher", key=key, expected=409, **{**voucher_fields, "memo": "Different"})
    run("approve-voucher", expected=409, voucher_id=voucher["id"])
    run("approve-voucher", "supervisor", voucher_id=voucher["id"])
    run("post-voucher", voucher_id=voucher["id"])
    run("post-voucher", expected=409, voucher_id=voucher["id"])
    run("reverse-voucher", voucher_id=voucher["id"], business_date=business_date, memo="Correction")

    run("create-product", code=suffix, name="Test product", rate="10.00", installments=4)
    proposal = run("propose-loan", "credit", member_id=member["id"], project_code=suffix,
                   product_code=suffix, principal="100.03")
    loan_id = proposal["id"]
    run("approve-loan", "credit", expected=403, loan_id=loan_id)
    run("approve-loan", "supervisor", loan_id=loan_id)
    disbursed = run("disburse-loan", "cashier", loan_id=loan_id, business_date=business_date)
    board = read(f"/dashboard?day={business_date}")
    assert board["counts"]["active"] >= 1 and board["counts"]["arrears"] >= 0
    assert any(row["product_code"] == suffix and Decimal(row["principal"]) == Decimal("100.03")
               for row in board["disbursed"])
    assert any(row["product_code"] == suffix for row in board["outstanding"])
    denied = api.get(f"/api/v1/operations/{office}/dashboard", headers=headers("specialist"))
    assert denied.status_code == 403, denied.text
    view = read(f"/loans/{loan_id}")
    assert sum(Decimal(item["principal"]) for item in view["schedule"]) == Decimal("100.03")
    assert sum(Decimal(item["interest"]) for item in view["schedule"]) == Decimal("10.00")
    run("repay-loan", "cashier", expected=409, loan_id=loan_id, business_date=business_date, amount="200")
    repayment = run("repay-loan", "cashier", loan_id=loan_id, business_date=business_date, amount="30.00")
    month = business_date[:7]
    collected = next(row for row in read(f"/dashboard?day={business_date}")["collected"] if row["month"] == month)
    run("correct-loan", loan_id=loan_id, business_date=business_date, reason="Duplicate entry", voucher_id=repayment["id"])
    after = next(row for row in read(f"/dashboard?day={business_date}")["collected"] if row["month"] == month)
    assert Decimal(collected["principal"]) + Decimal(collected["interest"]) \
        - Decimal(after["principal"]) - Decimal(after["interest"]) == Decimal("30.00")
    assert read(f"/loans/{loan_id}")["balance"] == {"principal": "100.03", "interest": "10.00"}
    full = run("repay-loan", "cashier", loan_id=loan_id, business_date=business_date, amount="110.03")
    assert read(f"/loans/{loan_id}")["loan"]["status"] == "settled"
    run("correct-loan", loan_id=loan_id, business_date=business_date, reason="Verify settlement reversal", voucher_id=full["id"])
    run("waive-loan", loan_id=loan_id, business_date=business_date, amount="10.00")
    run("write-off-loan", loan_id=loan_id, business_date=business_date)
    assert read(f"/loans/{loan_id}")["loan"]["status"] == "written_off"
    destination = initial["destination_groups"][0]
    run("transfer-member", member_id=member["id"], group_id=destination["id"],
        destination=destination["office_code"], reason="Moved to Savar")
    assert not any(row["id"] == member["id"] for row in read()["members"])
    assert any(row["id"] == member["id"] for row in read(branch="BR-SAV")["members"])
    assert any(row["member_id"] == member["id"] for row in read()["transfers"])
    companion = run("enroll", "credit", group_id=group["id"], name=f"Group member {suffix}", joined_on=business_date)
    migration = run("transfer-group", group_id=group["id"], destination="BR-SAV", reason="Move entire group")
    assert any(row["id"] == migration["id"] for row in read()["group_transfers"])
    assert any(row["id"] == companion["id"] and row["group_id"] == migration["destination_group"]
               for row in read(branch="BR-SAV")["members"])
    assert read(f"/loans/{loan_id}")["loan"]["disbursement_id"] == disbursed["disbursement_id"]
    trial = read(f"/ledger?through={business_date}")["trial_balance"]
    assert sum(Decimal(row["debit"]) for row in trial) == sum(Decimal(row["credit"]) for row in trial)
    def balance(rows):
        return {row["code"]: Decimal(row["debit"]) - Decimal(row["credit"]) for row in rows}
    assert balance(trial)["LOAN"] == balance(trial_before).get("LOAN", 0)
    assert balance(trial)["LOSS"] - balance(trial_before).get("LOSS", 0) == Decimal("100.03")
    run("record-handover", "cashier", business_date=business_date, group_id=group["id"],
        officer_id=officer["user_id"], category="loan", received="0", reason="Reversed receipts")
    run("close-day", business_date=business_date)
    run("close-period", business_date=business_date)
    assert run("draft-voucher", expected=409, **voucher_fields)["detail"] == "period_closed"
