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
