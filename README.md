# MF-ORM

MF-ORM is a browser-based microfinance and accounting suite for a Bangladeshi institution. The first delivery is a staff-facing client demo with all business modules enabled and synthetic data throughout.

The planned stack is React with JavaScript, FastAPI with Python, and Supabase Postgres and Auth. Phases 1–7 provide staff sign-in, scoped field operations, accounting, lending, savings and cash reconciliation, consolidation, specialist workflows, reporting, and simulated integrations. Signed-in staff land on a branch dashboard with loan pipeline and arrears counts and twelve-month disbursement and collection charts, served by `GET /api/v1/operations/{office}/dashboard`. The supplied Ascend reference artifacts stay outside Git.

## Run locally

Install Docker, the Supabase CLI, Node.js 22.12 or newer, and uv with Python 3.12 or newer. Start Docker, then run these commands from the repository root.

```sh
supabase start -x realtime,storage-api,imgproxy,postgrest,postgres-meta,studio,edge-runtime,logflare,vector,supavisor
supabase migration up
(cd backend && uv run --locked python -m mf_orm.seed)
(cd frontend && npm ci)
```

The local-only seed creates nine fictional Auth accounts and upserts their staff and office records. It writes ignored environment files for both applications and rotates the local database reader credential. Restart the API after rerunning it.

Start the API and frontend in separate terminals from the repository root.

```sh
(cd backend && uv run --locked uvicorn mf_orm.main:app --env-file .env --reload)
(cd frontend && npm run dev)
```

Open `http://127.0.0.1:5173`. Use `credit@mf-orm.example` for Mirpur branch access or `admin@mf-orm.example` for the full office tree. The local demo password is `Local-Demo-Only-2026!`. Additional aliases are `cashier`, `supervisor`, `accountant`, `regional`, `head`, `specialist`, and `savar-credit`, with the same domain. The language selector persists across reloads.

```sh
(cd backend && uv run --locked python -m pytest)
(cd frontend && npm run build)
```

The integration tests use the seeded local Supabase project and create uniquely named synthetic records in future test months. The seed also creates starter samities, a project, the demo chart, and loan, savings, and insurance products. Stop the local stack with `supabase stop` when finished.

## Presentation and recovery

Use the [separate presentation stack](DEMO.md#repeatable-presentation-stack) for rehearsals and repeatable fixture reset. For a local recovery rehearsal, install PostgreSQL 17 or newer client and server tools and run:

```sh
(cd backend && uv run --locked python -m mf_orm.recovery)
```

The command creates a temporary application-schema archive and a disposable PostgreSQL cluster. It checks row signatures across the restored tables and posted journal totals, then records the outcome under Administration. Production and Auth recovery have a separate [release gate](PRODUCTION.md).

## Documentation

| Document | Use |
|---|---|
| [Scope](SCOPE.md) | Product boundaries and release commitments |
| [Architecture](ARCHITECTURE.md) | Runtime, interfaces, and data boundaries |
| [Implementation plan](PLAN.md) | Milestones, dependencies, and exit criteria |
| [Feature parity](FEATURE_PARITY.md) | Ascend evidence and demo coverage |
| [Ascend evidence for Phases 5–7](REA_PHASES_5_7.md) | Static REA findings and open parity questions |
| [Ascend evidence for Phases 8–10](REA_PHASES_8_10.md) | Report, integration, access, and recovery evidence |
| [Production readiness](PRODUCTION.md) | Release gates, rehearsal, and cutover |
| [Domain rules](DOMAIN_RULES.md) | Financial invariants and unresolved legacy behavior |
| [Demo](DEMO.md) | Personas, synthetic scenarios, and walkthrough |
| [Verification](VERIFICATION.md) | Release checks and evidence requirements |
| [Agent guidance](CLAUDE.md) | Instructions for working in this repository |

Use an authorized Ascend installation and sanitized exports to verify behavior. Treat supplied backups and configuration as restricted reference material. Keep them out of application commits, build contexts, and demo environments.
