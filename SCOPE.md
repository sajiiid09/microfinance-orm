# Scope

## First delivery

Deliver a client demo of MF-ORM with every identified Ascend business module enabled and usable through appropriate staff roles. Demo records, input files, identities, and integration traffic are synthetic. Show complete workflows and reconcile their outputs. Label simulated providers and illustrative financial behavior in the relevant screens and reports.

## Operating model

- One institution with branches, regional offices, and head office.
- Staff access for field operations, cash handling, finance, regional and head-office functions, specialist modules, and administration.
- Online operation. During outages, staff resume after reconnecting and can safely retry a submission with an uncertain outcome.
- Bangla and English UI and report presentation. Default to BDT and the Asia/Dhaka business timezone. Preserve configured currency information where accounting workflows require it.
- Original web interface with equivalent business workflows and outputs. Replace internal file exchange and desktop utilities with web workflows. Preserve external formats where partners require them.

## Production boundary

Plan production separately. Use a separate deployment with an empty operational database and onboard records through MF-ORM. The institution must determine how obligations still open in Ascend are handled before cutover. Legacy records are reference evidence. Member-facing access, offline processing, and shared multi-institution hosting are outside this release.

Use the [feature matrix](FEATURE_PARITY.md) for capability coverage and [verification](VERIFICATION.md) for demo and production gates.
