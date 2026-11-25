# Working on MF-ORM

Read [scope](SCOPE.md), [architecture](ARCHITECTURE.md), and the current milestone in [plan](PLAN.md) before changing behavior. Use [feature parity](FEATURE_PARITY.md) for Ascend evidence and [domain rules](DOMAIN_RULES.md) for financial behavior. Update those records when evidence changes.

- Organize changes by business module. Use React JavaScript for the UI, FastAPI Python for business operations, and Supabase Postgres migrations for schema changes.
- Enforce staff role, office scope, and approval authority at the API. Financial posting, reversal, and balance logic belong on the server.
- Use decimal amounts, explicit business dates, atomic writes, and idempotency for financial commands. Preserve the audit trail and ledger links.
- Investigate an unresolved Ascend rule through authorized walkthroughs and exports. Identify illustrative demo decisions in code, documentation, and user-visible outputs where relevant.
- Use only synthetic fixtures and integration payloads. Keep reference installers, backups, exports, credentials, and local configuration out of commits and deployments.
- Test through normal entry points. Cover unauthorized access, retries, closed periods, and ledger reconciliation when changing a financial workflow. Follow [verification](VERIFICATION.md).
- Keep documentation aligned with shipped behavior. Describe runnable commands only after verifying them.
