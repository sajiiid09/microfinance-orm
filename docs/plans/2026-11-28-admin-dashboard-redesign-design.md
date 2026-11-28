# Admin dashboard redesign

Restyle the staff SPA after a Bootstrap 3 admin reference and add a branch loan dashboard.

## Shell

- Blue top bar (`#0f73ad`) with brand, language, signed-in email, and sign out.
- Light sidebar (`#f8f8f8`) with a menu search box and Font Awesome icons (`react-icons/fa`). Items are Dashboard plus the existing operation sections. Administration stays administrator-only.
- Page header with the section title and branch selector.

## Dashboard

- Four KPI panels in Bootstrap colours: pending (proposed), loans to disburse (approved), active, and in arrears.
- A blue "Branch dashboard" band followed by four Recharts charts in two columns: disbursed principal by product (stacked), disbursed vs collected (area), outstanding by product (donut), and loan collections split into principal and interest (line).
- The dashboard chunk is lazy-loaded so Recharts stays out of the main bundle.

## API

`GET /api/v1/operations/{office}/dashboard?day=YYYY-MM-DD` is read-only and restricted to `LOAN_READERS`.

- Counts come from loan status.
- Arrears counts active loans whose installments due on or before `day` exceed recorded loan events through `day`.
- Disbursements exclude reversed disbursement vouchers.
- Collections net repayment corrections through the original voucher source.
- Outstanding reuses the portfolio report query.

## Verification

The lifecycle integration test asserts the disbursement, outstanding, and collection figures, and that a specialist receives 403.

## Loading and actions (follow-up)

- Every loading state shows a shimmer skeleton shaped like the content it replaces: the workspace shell, dashboard tiles and charts, section action grid and tables, and record details. The "Loading money" dotLottie animation (`frontend/src/assets/loading-money.lottie`) plays centred over each skeleton. Reduced-motion users get static skeletons and a paused animation.
- Section actions are a "Quick actions" grid of colour-coded icon buttons instead of a dropdown. Green marks approve and collect actions, orange disburse and pay, red reject, waive, write-off and reversal, and blue create. The selected action stays filled and opens its form below with a matching accent bar. The Save button is green, larger, and shows a spinner while saving.
