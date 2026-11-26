# Production readiness and cutover

**Current decision is hold.** The local application-data restore passed. Production requires approved legacy results, partner evidence, hosted recovery, and institutional sign-off.

## Release evidence

| Gate | Owner and required evidence |
|---|---|
| Legacy finance | Finance and branch operations compare authorized Ascend inputs and outputs against MF-ORM. Include allocation and rounding, holidays, exceptions and reversals, savings maturity, closed-period behavior, and posted trial balances. Record the build, scope, worked examples, tolerances and approvals. |
| Regulatory formats | Compliance verifies applicable templates, periods, field definitions, and submission outputs. PKSF and MRA pages in this build are illustrative samples. |
| Live integrations | Integration owners obtain provider contracts, approved environments, and credentials through the institution. Verify authentic callbacks, business references, amount matching, reversals, retries, unknown outcomes, and settlement reconciliation. The current simulator does not implement live provider adapters. |
| Hosted restore | Platform operator configures backups and retention and restores to an isolated staging environment. Record recovery time, data-loss window, row and ledger checks, Auth recovery, and access control verification. |
| Access review | Security owner verifies staff identity, role and branch separation, login controls, privileged accounts, audit trails, and handling of secrets. |
| Cutover and obligations | Institution and finance owners sign the fresh-start treatment of open loan, savings, claims and payroll obligations. Identify the system of record for each and the accounting cutoff. |
| Institution approval | Authorized sponsor approves the reconciled pilot, readiness of staff and support, monitoring and rollback criteria, and the actual release decision. |

Keep signed evidence and production credentials in the institution's access-controlled systems. For the release checker, supply an external JSON document with a `checks` object. Every gate key listed in `backend/mf_orm/release_gate.py` requires `status` equal to `approved`, a reviewer, an ISO approval date, and an evidence reference. The checker validates the shape and environment. A release owner must verify the underlying evidence.

```sh
uv run --locked python -m mf_orm.release_gate --evidence /secure/approved-release.json --env-file /secure/mf-orm.env
```

Run that command from `backend`. The release-authorized API deployment sets `MF_ORM_ENV=production` and `MF_ORM_RELEASE_EVIDENCE` to the mounted attestation file. This mode fails startup when required checks are missing. Set a hosted HTTPS Supabase Auth issuer with asymmetric signing keys, disable simulation and the local shared secret, and use TLS certificate verification for Postgres.

## Staging and cutover sequence

1. Create a separate hosted staging and production project. Apply migrations using the migration identity. Provision the runtime role and Auth accounts through controlled administrative tooling. Use the browser publishable key and protect database and service credentials.
2. Serve the built frontend and proxy `/api` under the same HTTPS origin. Verify API readiness, staff sign-in, cross-branch denial, trial balance, and the absence of simulator actions. Configure dependency and log monitoring, and a staffed incident escalation path.
3. Rehearse application and Auth recovery in staging. Compare the restored balances and access controls to a known snapshot. The local recovery script verifies application tables with synthetic Auth references. Provider-managed backup retention, Auth credentials, and hosted failover require separate verification.
4. Run a reconciled pilot and approve the open-obligation plan. Freeze writes at the agreed business cutoff, capture evidence, and check sign-in and ledger activity before opening the new system. Stop rollout on unreconciled balances, access failures, or provider mismatches. Follow the approved cutoff and rollback plan for any transactions created after switch.
