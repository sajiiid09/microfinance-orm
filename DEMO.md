# Client demo

## Synthetic environment

Seed one institution with head office, one region, two branches, fictional staff and members, and configurable products. Give each staff persona a separate account. Keep provider traffic inside the simulator and show a visible simulation label for wallet, handheld and external exchange workflows. Label reports that use illustrative financial rules.

| Persona | Walkthrough |
|---|---|
| Branch credit officer | Enroll a member and group, create proposals, print a schedule and collection sheet, and enter repayments and savings. |
| Branch supervisor and cashier | Approve and disburse, accept officer cash, reconcile a discrepancy through an amendment, and inspect a linked correction. |
| Accountant | Set up accounts, approve and post a voucher, inspect the ledger and trial balance, and close the business day. |
| Regional and head-office staff | Compare both branches, inspect receipt status and aggregation, and generate financial, operational, PKSF and MRA sample reports. |
| Specialist staff | Issue insurance coverage and settle a claim, acquire and depreciate an asset, process payroll and incentive examples, and demonstrate special savings. |
| Administrator | Manage a staff role and office scope, review audit activity, show synthetic import feedback, and inspect release and recovery information. |

Run the core financial walkthrough first, then show exception and specialist cases. Exercise a simulated bKash success and duplicate notification, plus a handheld batch with one rejected row. Switch to Bangla during data entry and show a Bengali report output.

Before each presentation, reset the designated demo deployment to the documented seed, sign in with each persona, confirm the opening totals and report fixtures, and check simulation labels. Implement a reset that validates the demo environment before touching data. For Phases 1–4, use the [local setup and seed commands](README.md#run-locally). Use staff actions to enroll and transfer members, approve and post a voucher, and disburse and repay a loan. Use the administrator for branch selection, the supervisor for approvals, and the cashier for disbursement and collection. Full demo reset is a later milestone.


## Savings, consolidation, and specialist walkthrough

1. Open ordinary and special savings for a synthetic member. Record a loan repayment and savings deposits on the same day. In **Savings and collections**, compare expected cash to actual handover by group and category. Reconcile and close the day.
2. Close the branch month and submit a snapshot under **Consolidation**. Use the regional account to record receipt and the head-office account to review it. Repeat for Savar, then compare the reviewed rollup with both posted branch ledgers.
3. Use the specialist account to enroll a member in insurance or prepare a salary. Use separate reviewers and cashiers for payment. In **Fixed assets**, acquire an asset, post the next month's depreciation, and dispose of it. In **Payroll and incentives**, set an officer target for a month before it closes, then pay an earned incentive in a later period.

## Repeatable presentation stack

Prepare a separate local stack and deterministic synthetic scenario from the repository root.

```sh
(cd backend && uv run --locked python -m mf_orm.demo_stack prepare)
(cd backend && uv run --locked uvicorn mf_orm.main:app --env-file ../.demo-stack/backend/.env --port 8001)
(cd frontend && MF_ORM_VITE_ENV_DIR=../.demo-stack/frontend MF_ORM_API_PORT=8001 npm run dev -- --port 5174)
```

Open `http://127.0.0.1:5174` and use the [local staff accounts](README.md#run-locally). Presentation data includes both branches and a closed, reconciled business day on **2026-02-14**. It includes a rejected CSV row, wallet receipts, reviewed snapshots, an insurance claim, an asset, payroll, and a later incentive and depreciation entry. Use the same business date to render both English and Bangla reports and compare CSV or printed output.

To start over, stop the presentation front end and API before resetting. The following command replaces the marked presentation database on ports 56321 and 56322. It recreates synthetic staff and data and rotates the presentation runtime credential. Restart both processes after the reset.

```sh
(cd backend && uv run --locked python -m mf_orm.demo_stack reset --confirm mf-orm-presentation)
```

Keep the client walkthrough to the verified workflows. [Feature parity](FEATURE_PARITY.md) lists uncovered variants, and [production readiness](PRODUCTION.md) describes the separate release gate.
