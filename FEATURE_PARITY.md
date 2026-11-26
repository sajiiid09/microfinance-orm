# Ascend feature parity

Each row is an implementation and verification queue. Split rows into individually tracked screens, reports, and variants as the running installation is reviewed. **Docs** means operator help establishes a workflow. **Static** means shipped forms, menus, reports, or utilities establish a capability. All web equivalents are planned. Runtime availability and exact behavior remain open unless separately verified.

| Capability | Ascend evidence | Web equivalent and demo check |
|---|---|---|
| Enrollment and membership | Docs and `AscCustomer.dll` | Admit, renew, withdraw fees, deactivate and readmit. Search profiles, dependents, referrals, employment, attendance, poverty scoring, and impact records. Verify member history. |
| Groups and field structure | Docs and `AscCustomer.dll` | Configure samities, categories, officer mapping, locations, sales centers, collection options, and holidays. Transfer a member and a group between offices and verify access and history. |
| Passbooks | Docs and `AscAdmin.dll` | Issue a passbook, configure audit mappings, and compare audit output against transactions. |
| Loan setup and origination | Docs and `LoanProcessing.dll` | Configure schemes, sectors, guarantees, collateral, and fees. Search proposals and demonstrate individual and batch approvals and disbursements. Enter a synthetic opening record and print a schedule. |
| Loan servicing and exceptional cases | Docs and `LoanProcessing.dll` | Collect by member and group, correct errors, transfer loans, rebate, award cashback, reschedule, refinance, suspend interest, waive a target or balance, provision and adjust reserves, write off, and collect a written-off loan. Show defalcation records and the audit trail. |
| Product variants | Static in `LoanMain.dll` and `LoanReport.dll` | Demonstrate Prapti eligibility, preapproved and loyal member workflows, and water-credit detail with representative synthetic cases. Verify applicability and rules with operators. |
| Ordinary savings | Docs and `SavProcessing.dll` | Configure savings and opening balances, collect individually and by group, adjust, withdraw, transfer, and review interest and transaction reports. |
| Special savings | Static in `AscSpecialSavings.dll` | Configure policy, collect deposits, handle modifications and refunds, record nominees and death information, and print an FDR certificate and account statement. |
| Cash and daily operations | Docs and `LoanSavCashManagement.dll`, `AscAdmin.dll` | Generate a collection sheet, reconcile officer handover, amend reconciliation, process zero collections, configure automatic accounting mappings, and open and close a day. |
| Vouchers and general ledger | Docs and `AccTransaction.dll`, `AccPowerDeleg.dll` | Configure chart, subsidiaries, projects, currencies, rates, bank accounts, and transaction types. Enter journal and cash/bank vouchers, delegate and approve, post, and close books. Verify advice notes, bank certificates, and bank and head-office reconciliation. |
| Financial statements | Docs and `AccReportFiles.dll`, `CenAccConReport.dll` | Generate chart, ledger, trial balance, cash and bank books, receipts and expenditure, cash flow, income statement, balance sheet and notes, comparative statements, and schedules. Validate filters and totals. |
| Regional and central operations | Static in `RegionMain.dll`, `CenConsolidationPresentation.dll`, and the launcher | Configure office hierarchy and branch/project mapping. Show submission and receipt status, month controls, consolidated accounts and summaries, macroeconomic inputs, and reference target planning. Reconcile the rollup to two branches. |
| Insurance | Docs and `LoanSavGeneral.dll`, `InsuranceUserInterface.dll` | Configure benefits and family coverage, collect or refund premiums, search and approve claims, pay benefits, issue certificates, deactivate coverage, and demonstrate approved waiver and correction workflows. Include health, death, education, disaster, and livestock scenarios. |
| Fixed assets | Static in `FAMUserInterface.dll` | Configure suppliers, classes, accessories, and locations. Acquire, add, replace, relocate, transfer, depreciate, and dispose of assets. Record and pay a supplier liability and verify the register. |
| Payroll and incentives | Docs and `AscHR.dll` | Map staff to levels and payroll elements, process and disburse salary, and print payroll outputs. Configure officer targets, incentives, and allowances and demonstrate revocation. |
| Operational and regulatory reporting | Docs and `LoanReportFiles.dll`, `RegionReport.dll` | Show portfolio and collections reports by branch, officer, group, member, project and sector. Demonstrate arrears, recovery, interest, write-off, passbook audit, PKSF and MRA examples. Verify required report variants and partner formats before production. |
| Wallet and handheld | Static in `LoanMain.dll`, `LoanProcessing.dll`, and wallet transfer tools | Simulate bKash payment and handheld collection upload. Demonstrate success, rejection, duplicate delivery, and reconciliation. Confirm external formats and supported provider contracts before live use. |
| Staff access and administration | Static in launcher, `SecurityAdminMain.dll`, and recovery utilities | Demonstrate staff accounts, groups, explicit denials, scoped access, delegated approval, password reset, version information, and operational audit. Cover managed deployment and recovery in place of desktop installation and recovery. |
| Transfer, setup, and conversion | Docs, release notes, Access support files, and conversion utilities | Show transfer status and shared-database consolidation, synthetic import validation with rejected-row feedback, application release notices, and operator-visible backup and recovery history. Confirm any still-required external exchange format. |

Reference files are under `ASCEND_Update/Others` and `ASCEND_Update/Bin`. The loose update launcher reports assembly version 3.1.1.0. Record the actual running build and role with each verification. The database backup and schema archives are encrypted. Use authorized walkthroughs and sanitized output comparisons for procedure-backed rules. See [domain rules](DOMAIN_RULES.md).

## Phase 5–7 evidence and coverage

See [REA findings for Phases 5–7](REA_PHASES_5_7.md) for the implemented workflow slices, binary evidence, and outstanding variants. The current synthetic slices cover ordinary and special savings, loan and savings cash settlement, closed-month financial consolidation, insurance, fixed assets, payroll, and collection-based incentives. A shipped-resource name establishes the presence of a workflow, while production rules and exact variant coverage require the running build and comparison outputs.

## Presentation coverage and open variants

The dedicated presentation fixtures demonstrate only the implemented coverage below. Other discovered capabilities are still included in the parity queue.

| Area | Rehearsed or implemented coverage | Open coverage |
|---|---|---|
| Members and field | Member and group enrollment, passbooks, calendars, transfers | Fee handling, detailed profiles, referrals, audit and field variants |
| Lending and savings | Core lifecycle, adjustments, special maturity refund, reconciled receipts | Collateral, refinance, reschedule, product exceptions, batch group input, savings transfers and certificates |
| Finance and consolidation | Balanced voucher workflow, posted ledger, monthly snapshots | Alternate voucher and currency rules, interoffice exceptions, statement and portfolio variants |
| Specialist | Claims and payment, depreciation and disposal, payroll and incentives | Family and benefit variants, supplier credit, asset transfers, statutory payroll, allowance and revocation |
| Reports and exchange | Operational reports, illustrative regulatory samples, bilingual print and CSV, synthetic import and provider retries | Exact regulatory variants, partner formats and certified live integration |
| Administration and continuity | Scoped branch staff administration, local application-data rehearsal and demo reset | Custom permission groups, hosted Auth and data recovery, access review and production cutover |

See [REA Phases 8–10](REA_PHASES_8_10.md) for static evidence supporting the delivery workflows. Full client parity acceptance and production approval remain open.
