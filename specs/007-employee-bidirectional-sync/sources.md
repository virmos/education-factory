# Conserved user source — 2026-09-16

U01: “Use speckit to create new feature change 007. Also suggest a detail architecture”
U02: “This new feature 007 update 005-audit-employee-update”
U03: “All actions in HRE should update employee data in HRA, same with HRA”
U04: “But we should still keep a separate table for HRA employee”
U05: “The field that does not mutate when HRE update is the field ngày bắt đầu vào làm”
U06: “HRA can update employee code”
U07: “No deadlock should happen”
U08: User confirmed “Keep each system’s start date independent (recommended)”.
U09: User confirmed “Yes—synchronize creation and lifecycle too (recommended)”.
U10: User selected “Keep separate employee profiles per audit group”.

HTML whitespace in U05 is normalized; wording otherwise conserved. U08–U10 are explicit replies to clarification questions. Fanout to all linked profiles, lock budgets and legacy-data migration choices are engineering proposals, not additional user quotations.
