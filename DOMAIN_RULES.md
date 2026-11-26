# Domain rules

## Legacy evidence and demo decisions

| Topic | Ascend evidence | MF-ORM treatment |
|---|---|---|
| Cash handover | Operator help describes separate collection and cash receipt steps and one reconciliation per group, business day, and loan or savings category. | Track collection and acknowledgment separately. Require reconciliation before demo daily close. Record amendments with history. Verify variant behavior in the running build. |
| Voucher posting | Accounting help describes journal and cash/bank vouchers and manual posting by project. Approval and delegation screens exist in the update. | Model entry, approval, and posting as distinct states. Confirm approval conditions and account mappings for each transaction type. |
| Loan correction | Help documents same-day disbursement deletion restrictions and a MELA example in which the same-day collection must be removed first. | Demonstrate a linked reversal with dependency checks. Verify date limits, project-specific eligibility, and accounting impact before production. |
| Loan calculations | Installment and closing-amount procedure references occur in the binaries. | Verify rates, basis, rounding, holidays, overdue allocation, partial and excess collections, waivers, and refinancing with worked examples. Identify any demo formula as illustrative. |
| Savings and risk | Separate special-savings, provision, insurance, and depreciation procedures and forms exist. | Verify accrual, withdrawal and refund eligibility, claim limits, reserves, write-offs, and depreciation against exports. |
| Day, month, and book close | The supplied modules expose close routines and period controls. | Prevent posting into a closed period. Verify reopen authority, end-of-day accrual and posting order, and reporting cutoff against operators. |

## Invariants and examples

Use exact decimals and distinguish business date from event timestamp. Each posting balances, refers to its source operation, and appears once. Corrections link to the original operation and retain the original amounts, actor, and date. Prevent a financial command and a conflicting close from both succeeding.

A synthetic cash-handover example has BDT 800 in loan receipts and BDT 200 in savings receipts. The officer hands over BDT 1,000. Both categories reconcile separately, and the cash total agrees with the receipts. A retry of the same submission leaves those totals unchanged. This example tests consistency and assumes no provider fees or adjustments.

For an illustrative loan repayment of BDT 800 with BDT 700 principal and BDT 100 interest, the accounting entry debits cash BDT 800 and credits the appropriate loan and interest accounts by BDT 700 and BDT 100. The split is a synthetic fixture. Real account mapping and allocation timing require verification.

## Implemented demo policy for Phases 2–4

- Regional, head-office, and administrator roles can transfer members or groups between branches in the same region that they can access. Moving a group creates a destination group, moves its members, and archives the source with linked history. The receiving branch assigns a new officer. Proposed, approved, and active loans block a transfer. Historical loans and journals stay in their originating office.
- Manual vouchers use balanced BDT journal lines in a project and branch. The approver must differ from the creator. Posting requires approval. A correction creates an opposite posted journal linked to the original. Month close is per branch and permanent in this implementation. Closed months reject new financial activity dated to that month. Reversals can post to a later open month.
- Demo lending uses flat interest on the original principal, rounded half up to the nearest poisha. Principal and interest are split separately across weekly installments and remainder poisha go to the earliest installments. Terms are snapshotted at proposal. Group holidays are visible in the calendar. The illustrative schedule uses fixed seven-day spacing.
- Repayments pay outstanding interest first and then principal. Partial payments are allowed and amounts above the outstanding total are rejected. The last full payment settles the loan. This allocation is across the contract balance. Per-installment delinquency and accrual require further rules.
- Disbursement debits loan receivable and credits cash. Repayments debit cash and credit receivable and interest income. Principal waivers and write-offs debit loss expense and credit receivable. Write-off also removes the remaining unearned interest from the loan balance. Corrections reverse the latest unreversed servicing event first and can cancel a disbursement once all servicing events have been reversed.
- These rules are illustrative. Verify real holiday adjustments, accrued interest, repayment allocation, approval thresholds, reserve accounting, and correction rules before production.

## Implemented demo policy for Phases 5–7

- Ordinary savings allows deposits, withdrawals, and closure. Special savings requires a nominee and has a minimum refund term. Savings interest is one credit per account and calendar month after the opening month. The demo calculates it from the current balance times the annual rate divided by 12. Savings adjustments post to a designated adjustment account. A transfer requires closing the member’s open savings accounts first.
- The collection sheet tracks loan repayments and savings deposits separately by branch, group, and business date. A cash acknowledgment posts no second journal. Amendments append a new version, and day close requires the latest acknowledged amounts to match the collection journals. A loan repayment reversal contributes a signed correction on its effective day. Pre-existing Phase 4 repayments stay in the ledger and have no retroactively inferred handover records.
- Months with unclosed receipt days or unposted vouchers cannot close. Submit closed months once. Apply project mappings when capturing each snapshot. A regional officer receives it, then a separate head-office officer or administrator reviews it. Rollups include reviewed snapshots only.
- Insurance demo coverage requires a premium in the claim month before or on the claim date. Approved and paid claims count against the policy benefit limit. Claims use separate filing and approval, then post when paid.
- Fixed assets use straight-line depreciation with no demo residual value, starting in the month after acquisition. Compute cumulative depreciation at each month boundary and post the difference. Disposal compares the proceeds with the carrying value and posts a gain or loss.
- Payroll expense is gross salary. Cash is the net amount, and deductions credit a payable. An incentive uses the excess of acknowledged loan collections over the officer’s target for a closed month, multiplied by the configured percentage. Pay it once in a later open period. No statutory tax, allowance, or clawback formula is implied.

See [REA findings](REA_PHASES_5_7.md) for references and legacy gaps.
