# Ten-phase development roadmap

Build and validate each phase before moving to its dependents. The first client demo follows Phase 9. Phase 10 applies to the later production deployment.

| Phase | Deliverable | Exit criterion |
|---|---|---|
| 1. Foundation | React and FastAPI workspace, Supabase schema and Auth, staff roles and office scope, isolated synthetic bootstrap, Bangla and English workspace | Seed and sign in as a staff persona, see only permitted offices, switch language, and pass access and database checks |
| 2. Membership and field operations | Members, groups, enrollment, assignments, passbooks, calendars, and transfers | Enroll and transfer synthetic members with scoped access and history |
| 3. Accounting foundations | Chart of accounts, projects, vouchers, approvals, ledger, reversal and period controls | Post a balanced voucher, reconcile a trial balance, and reject invalid or duplicate postings |
| 4. Loan origination and servicing | Products, proposals, approval, disbursement, schedules, repayments, and exceptional servicing | Complete a synthetic loan lifecycle and reconcile it to the ledger |
| 5. Savings and collection day | Ordinary and special savings, collection sheets, cash handover, reconciliation and daily close | Reconcile loan and savings receipts through one closed business day |
| 6. Regional and head-office operations | Reporting hierarchy, period controls, submitted results and consolidated finance | Reconcile two branches to a head-office rollup |
| 7. Specialist modules | Insurance, fixed assets, payroll and officer incentives | Complete representative specialist workflows and verify downstream financial effects |
| 8. Reporting, integrations and administration | Operational and regulatory report variants, synthetic import, simulated wallet and handheld, administration and recovery | Demonstrate outputs, rejected rows, duplicate events, scoped administration and recovery history |
| 9. Client demo readiness | Complete parity matrix and rehearse the bilingual synthetic presentation | Every discovered capability has a working scenario or documented equivalent, and the demo verification gate passes |
| 10. Production readiness | Confirm legacy financial behavior, certify required integrations, rehearse recovery and plan fresh cutover | Domain owners approve applicable outputs, live integrations and handling of open obligations |

## Phase 1 contract

Use a same-origin API path with a Vite development proxy. The browser signs in through Supabase Auth. FastAPI validates signed access tokens, loads active staff scope from a private Postgres schema, and exposes the authenticated workspace. A local-only bootstrap creates fictional Auth accounts and upserts the office hierarchy and memberships. Keep business records and financial commands in their later phases.

## Implemented demo workflows

- **Phase 2.** Branch groups and meeting days, credit-officer assignments, member enrollment and readmission, passbook issuance, holidays, and same-region member and group transfers with history.
- **Phase 3.** Chart and project setup, balanced manual vouchers, separate approval and posting, linked reversals, posted ledger, trial balance, and branch month close.
- **Phase 4.** Product terms, proposals and decisions, cash disbursement, weekly schedules, partial and full repayment, principal waivers, write-off, and linked corrections. Financial operations post to the same ledger.

- **Phase 5.** Ordinary and special savings, account statements, deposits and withdrawals, adjustments, periodic interest, refunds, collection sheets, versioned cash handovers, and ledger-checked day close.
- **Phase 6.** Closed-month snapshots with branch project mapping, regional receipt, head-office approval, and reviewed two-branch totals.
- **Phase 7.** Insurance policy, premium and claim payout, fixed asset acquisition/depreciation/disposal, payroll, and officer targets and incentives. Each financial event posts to the shared ledger.

Additional Ascend variants remain in [feature parity](FEATURE_PARITY.md). Examples include fee handling, payroll-linked approvals, loan refinancing and rescheduling, collateral, and specialized products. [REA findings](REA_PHASES_5_7.md) track additional savings, consolidation and specialist variants. Verification may place a variant in a follow-on implementation slice before the Phase 9 gate.

## Delivery and readiness status

| Phase | Implemented | Still open |
|---|---|---|
| 8 | Branch reports, bilingual print and CSV, illustrative PKSF and MRA samples, synthetic member and handheld imports, simulated wallet, branch staff administration, and local recovery history | Exact regulatory, reporting, permissions, and partner variants in [feature parity](FEATURE_PARITY.md) |
| 9 | Isolated resettable presentation stack and a repeatable synthetic workflow across two reviewed branches | Complete remaining feature variants and obtain client acceptance of the walkthrough |
| 10 | Application-data restore rehearsal, readiness endpoint, startup and release gates, and a cutover runbook | Authorized production evidence, live integrations, hosted recovery, handling of open obligations, and institutional sign-off |

See [production readiness](PRODUCTION.md) for release keys and owners.
