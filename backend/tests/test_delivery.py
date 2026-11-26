from datetime import date
from uuid import uuid4

from test_workspace import stack

from mf_orm.release_gate import REQUIRED, verify
from mf_orm.seed import DEMO_PASSWORD


def test_report_csv_import_provider_dedup_and_branch_admin(stack):
    api, auth = stack
    office = "BR-MIR"
    day = "2200-06-10"
    unique = uuid4().hex[:12]
    tokens = {}

    def request(alias, method, path, payload=None, status=200):
        if alias not in tokens:
            token = auth.post("/token?grant_type=password", json={
                "email": f"{alias}@mf-orm.example", "password": DEMO_PASSWORD,
            })
            token.raise_for_status()
            tokens[alias] = token.json()["access_token"]
        result = api.request(method, f"/api/v1/{path}", json=payload, headers={
            "Authorization": f"Bearer {tokens[alias]}", "Idempotency-Key": str(uuid4()),
        })
        assert result.status_code == status, result.text
        return result

    def command(name, alias="admin", status=200, **payload):
        return request(alias, "POST", f"commands/{name}", {"office": office, **payload}, status).json()

    assert request("admin", "GET", "readiness").json() == {"status": "ready"}
    state = request("admin", "GET", f"operations/{office}").json()
    group = next(item for item in state["groups"] if item["name"] == "Mirpur Demo Samity")
    text = f"name,group_id,joined_on\nSynthetic {unique},{group['id']},{day}\nRejected,invalid,invalid"
    imported = command("import-members", "supervisor", content=text)
    assert [row["status"] for row in imported["rows"]] == ["applied", "rejected"]
    request("cashier", "GET", f"operations/{office}/imports/{imported['batch']['id']}", status=403)
    request("supervisor", "GET", f"operations/{office}/imports/{imported['batch']['id']}")

    loan = command("propose-loan", "credit", member_id=imported["rows"][0]["record_id"],
                   project_code="DEMO", product_code="WEEKLY", principal="500")
    command("approve-loan", "supervisor", loan_id=loan["id"])
    command("disburse-loan", "cashier", loan_id=loan["id"], business_date=day)
    payment = {"loan_id": loan["id"], "business_date": day, "amount": "50",
               "reference": f"W{unique}", "outcome": "confirmed"}
    confirmed = command("simulate-wallet", "cashier", **payment)
    assert confirmed["status"] == "applied"
    assert command("simulate-wallet", "cashier", **payment)["duplicate"] is True
    assert command("simulate-wallet", "cashier", status=409, **{**payment, "amount": "51"})[
        "detail"
    ] == "provider_reference_conflict"
    declined = command("simulate-wallet", "cashier", **{**payment, "reference": f"D{unique}", "outcome": "declined"})
    assert declined["voucher_id"] is None and declined["status"] == "rejected"
    valid = f"{loan['id']},{day},100,H{unique}"
    batch = command("import-handheld", "cashier",
                    content=f"loan_id,business_date,amount,reference\n{valid}\n{valid}\nbad,{day},1,X")
    assert [row["status"] for row in batch["rows"]] == ["applied", "duplicate", "rejected"]
    data = request("admin", "GET", f"operations/{office}/loans/{loan['id']}").json()
    assert data["balance"] == {"principal": "400.00", "interest": "0.00"}
    assert len(data["history"]) == 2

    report_url = f"operations/{office}/reports/mra-sample?day={day}&language=bn"
    report = request("admin", "GET", report_url).json()
    assert report["sample"] and "নমুনা" in report["title"]
    csv = request("admin", "GET", f"{report_url}&output=csv")
    assert csv.content.startswith(b"\xef\xbb\xbf")
    assert "নিয়ন্ত্রক" in csv.text
    request("credit", "GET", report_url, status=403)
    request("credit", "GET", f"operations/BR-SAV/reports/portfolio?day={day}", status=403)

    subject = next(row for row in state["branch_staff"] if row["role"] == "specialist")
    apply = {"staff_id": subject["user_id"], "role": subject["role"], "reason": "Test access control"}
    command("change-staff-access", "supervisor", status=403, **apply, active=False)
    command("change-staff-access", **apply, active=False)
    try:
        request("specialist", "GET", "workspace", status=403)
    finally:
        command("change-staff-access", **apply, active=True)
    assert isinstance(request("admin", "GET", f"operations/{office}").json()["recovery_history"], list)


def test_release_gate_blocks_local_and_requires_all_attestations():
    assert len(verify({}, {})) == len(REQUIRED) + 2
    evidence = {"checks": {key: {
        "status": "approved", "reviewer": "Synthetic reviewer", "evidence": f"test:{key}",
        "date": date.today().isoformat(),
    } for key in REQUIRED}}
    settings = {
        "MF_ORM_AUTH_ISSUER": "https://project.example/auth/v1",
        "MF_ORM_DATABASE_URL": "postgresql://app@example.org/app?sslmode=verify-full",
    }
    assert verify(evidence, settings) == []
    assert verify(evidence, {**settings, "MF_ORM_SIMULATION_ENABLED": "1"})
