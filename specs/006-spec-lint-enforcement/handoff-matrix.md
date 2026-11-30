# Obligation and task-generation handoff

Status: planned, unexecuted. IDs below are reserved, not existing tasks/tests. Every scenario has independent fail-first/implementation/verification tasks. Shared implementation tasks may be consolidated only with explicit variant edges; preserve separate assertion results. Foundation/release tasks follow the reserved range.

| Obligation | Requirement | Scenario | Consumer | Evaluator task | Implementation task | Verification task | Work package |
|---|---|---|---|---|---|---|---|
| OB-001 | FR-001 | SCN-001 schema-invalid | C01 | T001 | T002 | T003 | W02 |
| OB-002 | FR-001 | SCN-002 version-unsupported | C01 | T004 | T005 | T006 | W02 |
| OB-003 | FR-002 | SCN-003 ledger-malformed | C01 | T007 | T008 | T009 | W02 |
| OB-004 | FR-003 | SCN-004 clause-coordinated-delete | C02 | T010 | T011 | T012 | W04 |
| OB-005 | FR-003 | SCN-005 comment-body-edited | C02 | T013 | T014 | T015 | W04 |
| OB-006 | FR-004 | SCN-006 harness-rule-omitted | C02 | T016 | T017 | T018 | W04 |
| OB-007 | FR-004 | SCN-007 policy-added | C02 | T019 | T020 | T021 | W04 |
| OB-008 | FR-005 | SCN-008 consumer-details-missing | C03 | T022 | T023 | T024 | W05 |
| OB-009 | FR-005 | SCN-009 sibling-export-omitted | C03 | T025 | T026 | T027 | W05 |
| OB-010 | FR-006 | SCN-010 field-contracts-omitted | C03 | T028 | T029 | T030 | W05 |
| OB-011 | FR-006 | SCN-011 readonly-postback | C03 | T031 | T032 | T033 | W05 |
| OB-012 | FR-007 | SCN-012 wrong-task-binding | C04 | T034 | T035 | T036 | W05 |
| OB-013 | FR-007 | SCN-013 verification-missing | C04 | T037 | T038 | T039 | W05 |
| OB-014 | FR-008 | SCN-014 keyword-only-lenses | C04 | T040 | T041 | T042 | W05 |
| OB-015 | FR-008 | SCN-015 unreviewed-na | C04 | T043 | T044 | T045 | W05 |
| OB-016 | FR-009 | SCN-016 canonical-missing | C03 | T046 | T047 | T048 | W02 |
| OB-017 | FR-009 | SCN-017 acceptance-tbd | C03 | T049 | T050 | T051 | W02 |
| OB-018 | FR-010 | SCN-018 untrusted-receipt | C06 | T052 | T053 | T054 | W03 |
| OB-019 | FR-010 | SCN-019 self-signed-receipt | C06 | T055 | T056 | T057 | W03 |
| OB-020 | FR-011 | SCN-020 failed-verdict | C06 | T058 | T059 | T060 | W03 |
| OB-021 | FR-011 | SCN-021 zero-scenarios | C06 | T061 | T062 | T063 | W03 |
| OB-022 | FR-011 | SCN-022 skipped-child | C06 | T064 | T065 | T066 | W03 |
| OB-023 | FR-012 | SCN-023 self-review | C02 | T067 | T068 | T069 | W04 |
| OB-024 | FR-013 | SCN-024 standalone-pack | C05 | T070 | T071 | T072 | W06 |
| OB-025 | FR-013 | SCN-025 selection-rename-delete | C05 | T073 | T074 | T075 | W06 |
| OB-026 | FR-014 | SCN-026 skip-stage | C07 | T076 | T077 | T078 | W07 |
| OB-027 | FR-014 | SCN-027 manual-promotion | C08 | T079 | T080 | T081 | W07 |
| OB-028 | FR-015 | SCN-028 adapter-skipped | C07 | T082 | T083 | T084 | W07 |
| OB-029 | FR-016 | SCN-029 clean-ci | C08 | T085 | T086 | T087 | W08 |
| OB-030 | FR-017 | SCN-030 baseline-abuse | C05 | T088 | T089 | T090 | W09 |
| OB-031 | FR-018 | SCN-031 docs-claims | C09 | T091 | T092 | T093 | W10 |
| OB-032 | ER-001 | SCN-032 input-race | C07 | T094 | T095 | T096 | W07 |
| OB-033 | ER-001 | SCN-033 crash-report | C07 | T097 | T098 | T099 | W07 |
| OB-034 | ER-002 | SCN-034 stale-clock | C06 | T100 | T101 | T102 | W03 |
| OB-035 | ER-002 | SCN-035 adapter-timeout | C06 | T103 | T104 | T105 | W03 |
| OB-036 | ER-003 | SCN-036 foreign-scope | C06 | T106 | T107 | T108 | W03 |
| OB-037 | ER-004 | SCN-037 parser-path | C01 | T109 | T110 | T111 | W02 |
| OB-038 | NFR-001 | SCN-038 determinism | C01 | T112 | T113 | T114 | W06 |
| OB-039 | NFR-002 | SCN-039 bounded-scale | C05 | T115 | T116 | T117 | W10 |
| OB-040 | NFR-003 | SCN-040 ownership | C08 | T118 | T119 | T120 | W01 |
| OB-041 | NFR-004 | SCN-041 fresh-install | C08 | T121 | T122 | T123 | W08 |
| OB-042 | FR-001 | SCN-042 schema-invalid-variant-2 | C01 | T124 | T125 | T126 | W02 |
| OB-043 | FR-002 | SCN-043 ledger-malformed-variant-2 | C01 | T127 | T128 | T129 | W02 |
| OB-044 | FR-011 | SCN-044 skipped-child-variant-2 | C06 | T130 | T131 | T132 | W03 |
| OB-045 | FR-012 | SCN-045 self-review-variant-2 | C02 | T133 | T134 | T135 | W04 |
| OB-046 | FR-013 | SCN-046 selection-rename-delete-variant-2 | C05 | T136 | T137 | T138 | W06 |
| OB-047 | FR-013 | SCN-047 selection-rename-delete-variant-3 | C05 | T139 | T140 | T141 | W06 |
| OB-048 | FR-017 | SCN-048 baseline-abuse-variant-2 | C05 | T142 | T143 | T144 | W09 |
| OB-049 | FR-017 | SCN-049 baseline-abuse-variant-3 | C05 | T145 | T146 | T147 | W09 |
| OB-050 | ER-002 | SCN-050 stale-clock-variant-2 | C06 | T148 | T149 | T150 | W03 |
| OB-051 | ER-002 | SCN-051 stale-clock-variant-3 | C06 | T151 | T152 | T153 | W03 |
| OB-052 | ER-003 | SCN-052 foreign-scope-variant-2 | C06 | T154 | T155 | T156 | W03 |
| OB-053 | ER-003 | SCN-053 foreign-scope-variant-3 | C06 | T157 | T158 | T159 | W03 |
| OB-054 | ER-004 | SCN-054 parser-path-variant-2 | C01 | T160 | T161 | T162 | W02 |
| OB-055 | ER-004 | SCN-055 parser-path-variant-3 | C01 | T163 | T164 | T165 | W02 |
| OB-056 | ER-004 | SCN-056 parser-path-variant-4 | C01 | T166 | T167 | T168 | W02 |
| OB-057 | ER-004 | SCN-057 parser-path-variant-5 | C01 | T169 | T170 | T171 | W02 |
| OB-058 | ER-001 | SCN-058 post-compare-race | C07 | T172 | T173 | T174 | W07 |
| OB-059 | FR-012 | SCN-059 review-provider-missing | C02 | T175 | T176 | T177 | W04 |
| OB-060 | FR-012 | SCN-060 review-revoked | C02 | T178 | T179 | T180 | W04 |
| OB-061 | FR-011 | SCN-061 cleanup-failed | C06 | T181 | T182 | T183 | W03 |
| OB-062 | FR-010 | SCN-062 fixture-admission | C06 | T184 | T185 | T186 | W03 |
| OB-063 | FR-010 | SCN-063 manifest-drift | C06 | T187 | T188 | T189 | W03 |
| OB-064 | FR-010 | SCN-064 routing-drift | C06 | T190 | T191 | T192 | W03 |

Use scenario-catalog.json for the exact stage, target/control, exit and related IDs. All positive controls run at the same requested stage. Test fixture provider results are diagnostic-only; production admission requires the complementary trusted integration. Capture raw input files, actual subprocess output and intended assertion failures; never count setup exceptions as rejection.
