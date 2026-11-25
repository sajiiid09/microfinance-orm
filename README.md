# MF-ORM

MF-ORM is a browser-based microfinance and accounting suite for a Bangladeshi institution. The first delivery is a staff-facing client demo with all business modules enabled and synthetic data throughout.

The planned stack is React with JavaScript, FastAPI with Python, and Supabase Postgres and Auth. This repository currently contains the design documentation and the supplied Ascend reference artifacts. Application setup commands will be added when the application exists.

## Documentation

| Document | Use |
|---|---|
| [Scope](SCOPE.md) | Product boundaries and release commitments |
| [Architecture](ARCHITECTURE.md) | Runtime, interfaces, and data boundaries |
| [Implementation plan](PLAN.md) | Milestones, dependencies, and exit criteria |
| [Feature parity](FEATURE_PARITY.md) | Ascend evidence and demo coverage |
| [Domain rules](DOMAIN_RULES.md) | Financial invariants and unresolved legacy behavior |
| [Demo](DEMO.md) | Personas, synthetic scenarios, and walkthrough |
| [Verification](VERIFICATION.md) | Release checks and evidence requirements |
| [Agent guidance](CLAUDE.md) | Instructions for working in this repository |

Use an authorized Ascend installation and sanitized exports to verify behavior. Treat supplied backups and configuration as restricted reference material. Keep them out of application commits, build contexts, and demo environments.
