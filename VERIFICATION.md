# Verification and release gates

## Client demo gate

| Check | Expected result |
|---|---|
| Module reachability | Each [parity entry](FEATURE_PARITY.md) has a walkthrough or an explicit web equivalent reachable by an appropriate persona. |
| Financial chain | Disbursement, partial and excess payment, savings deposit and withdrawal, cash handover, posting, and linked reversal give the expected balances and journals. Cash, ledger, reports, and consolidation agree. |
| Retry and close | Duplicate submissions produce one result. An interrupted submission can be safely resolved after reconnecting. Concurrent close and posting respect the period boundary. |
| Permissions | Staff can access only allowed offices and commands. Approval separation and delegated limits apply. Audit history identifies the actor and business date. |
| Locales and outputs | Bangla and English UI, representative printed reports, and exports display valid text, amounts, and dates. |
| Repeatability | Reset and rerun from synthetic seed. Simulated provider successes, rejections, duplicates, and uncertain outcomes reconcile visibly. |

## Later production gate

For each material legacy rule, record the Ascend build, office and role, inputs, workflow, expected amounts and dates, record or report identifiers, and MF-ORM comparison results. Use authorized exports and keep them outside demo fixtures and source control. Check loan allocation and interest, savings lifecycle, loss and depreciation calculations, insurance and payroll rules, daily and period closing, and ledger ties across offices. Obtain domain-owner approval for unresolved variants, supported partner formats and the handling of open Ascend obligations.

Verify required provider integrations against approved specifications or sandboxes, rehearsal of backup and restore, production access and deployment isolation, and the fresh-start operating process. Demo approval is tracked independently from production readiness.

## Phases 5–7 local integration check

Run the backend suite against the migrated and seeded local Supabase stack. The combined scenario exercises savings deposits with retry, withdrawal and adjustment, special deposit maturity, interest uniqueness, claim eligibility and payout, payroll approval and payout, depreciation and disposal, incentive settlement, and branch access. It checks collection amendment history, rejects closing an unreconciled day, and ties both reviewed snapshots to source journal lines by project. The scenario uses synthetic records in isolated future months of the local demo database.

## Phases 8–10 delivery evidence

- The local suite checks bilingual report content and CSV, mixed-result member and handheld imports, stable provider references, disabled staff access, scope boundaries, and production gate validation.
- The presentation rehearsal verifies a full reset in the dedicated stack. The browser walkthrough covers both report languages, CSV and printable PDF output, an import rejection, duplicate wallet delivery, two reviewed branches, and branch administration.
- The recovery command restores the application schema to a disposable local cluster using a source snapshot, compares restored table signatures, and balances posted journal totals. The administration history records the result.
- Production startup rejects missing attestations. Required live evidence and full client acceptance remain open. See [production readiness](PRODUCTION.md).
