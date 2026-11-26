# Ascend evidence for Phases 8–10

REA performed static managed-artifact and member inspection on the supplied Ascend builds. These observations support workflow design. Exact calculations, configured permissions, and external formats require the running deployment, outputs, or partner evidence.

| Area | Observed evidence | Implementation and limit |
|---|---|---|
| Operational and regulatory reports | `LoanReportFiles.dll` evidence `ev_d33dd890220de21d0fd8c2a491e84ef415904a69f9601353b212fca5d4d66f4e` contains collection sheets, savings transactions, overdue, and PKSF resources. `AccReportFiles.dll` evidence `ev_a6d5d20a62b337dbc507d3c15bd3ee871e3eefdc65ed8405de7bbb9a079a16e3` includes Ledger and PKSF receipt/payment resources. | Branch report views, CSV and printing. PKSF and MRA samples are illustrative, with no regulatory submission claim. |
| Handheld and wallet | `LoanProcessing.dll` evidence `ev_1df2c324f01e1ee7ad86d15d7c1e5c391703be60738ef5504cda9e13956d1144` includes the PDA collection resource. Wallet transfer executables are identified by `ev_4f6312c89b1841cefbbcc620fa014da40b41c8a8f300eea5df3737c6c5925713` and `ev_6e5d6f285f01563925c27d9445f694169ee488affc09082fd0c02444bf1bd0a3`. The send binary contains an FTP upload form. | Simulate with synthetic CSV and wallet outcomes. Test duplicate references and failed rows. Production protocols and provider certification remain open. |
| Staff access | `SecurityAdminMain.dll` evidence `ev_68a678b73a57b1320460a7ebd3fbb4ed61da3862fc360b91dfa83ecbe1e31148` exposes user amendment, group screen permissions, and explicit denials. | Administrator can enable, disable, or change an existing branch staff assignment with an audit record. Custom group permission design remains open. |
| Recovery | `AscendDataRestore.exe` evidence `ev_5d56818a1c88a0760e1651fd5d94112f0b2a29b2add87e4e1cf30c76ba312061` exposes a restore form. Member evidence `ev_f157caf7d1b5fa11df6c966000bc5e801dbf666b4eaff9c70de4afeb43ba1b32` includes backup history and database restore routines. | Rehearse a scoped local Postgres application restore. Expose backup and rehearsal outcomes to administrators. Hosted recovery, Auth recovery and institutional acceptance remain open. |

Remaining feature variants are indexed in [Feature parity](FEATURE_PARITY.md) and [Phases 5–7 evidence](REA_PHASES_5_7.md).
