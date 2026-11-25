# Architecture

MF-ORM uses a modular monolith with a shared Postgres database. Deploy the API and worker from the same Python codebase. Serve the React JavaScript SPA separately.

```mermaid
flowchart LR
    Staff --> SPA[React SPA]
    SPA --> Auth[Supabase Auth]
    SPA --> API[FastAPI /api/v1]
    API --> DB[(Supabase Postgres)]
    Worker[Python worker] --> DB
    Worker --> Provider[Integration or simulator]
```

## Domains

| Domain | Owns |
|---|---|
| Identity and organization | Staff memberships, roles, office hierarchy, and delegation |
| Membership and field operations | Members, groups, officer assignments, passbooks, and calendars |
| Lending and savings | Products, contracts, schedules, transactions, and reversals |
| Cash and accounting | Cash handover, reconciliation, accounts, vouchers, journals, and close |
| Specialist operations | Insurance, assets, payroll, and incentives |
| Reporting and integration | Report definitions, exports, import staging, and provider jobs |

Modules access another module’s financial records through explicit operations or defined read models. Consolidation uses authorized rollups of shared data.

## Identity and API

The SPA obtains a staff session from Supabase Auth and sends a bearer token to FastAPI. Validate token signature, issuer, audience, and expiry, then load the active staff membership from Postgres. Authorize every protected operation against its role, office scope, and delegated authority. Scope searches and reports as well as writes. Use server-only database credentials with least privilege. Keep operational tables behind the API and use separate roles for runtime and migrations.

Use resource endpoints for reads and explicit commands for approval, posting, closing, and reversal. Use decimal strings for amounts, ISO dates for business dates, and a stable error code plus request identifier for errors. Return a clear conflict for a closed period, stale state, or an idempotency key reused with different input. Return a job identifier for long operations and expose authorized status and result retrieval.

## Consistency and jobs

Within one transaction, validate current state, apply the business operation, write any journal due at that step, and record audit and idempotency results. Guard competing changes to the same account or period with database coordination and constraints. Carry stable references between source transactions, cash receipts, and postings.

Persist jobs before processing. Record attempts and outcomes, resume recoverable work, and deduplicate external effects using stable references. A provider timeout with an unknown outcome goes to status reconciliation. A report stores its parameters and reporting date so staff can explain the numbers it presents.

## Deployments

Use separate Supabase projects and credentials for demo and production. Seed and reset the demo only. Deliver production configuration through controlled administrative setup. Choose hosting and operational targets before production readiness, then validate backup recovery against those targets.
