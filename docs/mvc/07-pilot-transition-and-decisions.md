# Required MVC deployment, risks, decisions, and source notes

The expanded MVC must meet all six evidence-backed requirements in [document 08](08-mandatory-mvc-capabilities.md). Production deployment, actual trained inference, vendor integration, applicable legal obligations and authorized outcome studies are now required MVC work. Public demos use fictional individual records; real field validation starts only after the exact cohort/purpose is authorized. The original [plan.md](../../plan.md) remains a reference whose time-sensitive assertions need deployment-specific review.

## Decision register

| Decision | Default | Alternatives / reason rejected or deferred | Reconsideration trigger and cost | Responsibility |
| --- | --- | --- | --- | --- |
| D01: lead workflow | Class pattern → group check/handoff → evidence reuse | Individual AI hypothesis as headline does not prove team/time value; generic chatbot is not traceable enough | Teachers report no group/handoff need; preserve evidence/reporting core, simplify assignments | Product owner + C1/C2 task study |
| D02: MVC storage | PostgreSQL for acceptance, scoped repositories/policies and migrations | SQLite retained only as old/dev fixture; it does not close production acceptance | Required now under A4; migrate and verify actual queries/policies/restore | Technical lead + T23/E17 |
| D03: frontend | Retain visual system, extract explicit native modules | Full framework rewrite before fixing semantics increases rework | State/UI maintenance exceeds demonstrated benefit; preserve API/contracts and replace views incrementally | Frontend engineer + E03/E12 |
| D04: model | Required supervised task-trained concept ranker; deterministic claim compiler and renderer | Pass-through or unadapted API alone insufficient; uncontrolled learner generation rejected | A1 requires rights-cleared training, held-out baseline gain and deployed checkpoint; replacement reopens evaluation | ML lead + curriculum owner |
| D05: interaction style | Bounded synchronous domain commands plus durable vendor outbox/jobs and bounded trained inference | Streaming and distributed microservices add unnecessary complexity | Required external operations run outside locks; extend workers only for measured capacity/isolation needs | Backend + integration engineer |
| D06: curriculum slice | 8–12 concepts, original reviewed items and metadata pointers | Broad graph/full textbook ingestion increases content-review cost before usefulness is established | New unit has teacher demand and review/rights budget; add versioned snapshot | Curriculum specialist |
| D07: integration | One actual school-selected supported vendor interface with receipt/readback and approved revision scope | Universal vendor sync not assumed; local export/mock alone insufficient; hidden browser bridge rejected | A3 blocks acceptance until real interface/access and reconciliation tests exist | Integration engineer + school/vendor owner |
| D08: import errors | Block entire file until unresolved errors are corrected | Silent accepted-subset commit makes counts and teacher intent ambiguous | Teacher study shows strong need for explicit exclusion mode; separately specify report/count/approval semantics | Product + backend |
| D09: hosting | Approved production-shaped environment, real identity, isolated test/live tenants | Current loopback server/fixed teacher cannot meet A4 or support the real outcome study | Required now; material host/identity/data-flow changes reopen security/legal gate | Platform/security lead |

Architecture decisions have real reversal costs: database migration includes foreign keys, policies and restore; model changes include evaluation and semantic gates; content changes include teacher review and stale-output handling. None is a zero-cost “adapter swap.”

## Runtime dependency adoption and failure behavior

| Dependency | Debug/support path | Failure/fallback | Change/exit path |
| --- | --- | --- | --- |
| Production database | Redacted request IDs, migration/policy version, logical counts and backup/restore tools | Transient lock/conflict gets bounded whole-transaction retry; corruption triggers approved recovery with verified RPO/RTO | Versioned logical migration, encrypted consistent backup/PITR and tested restoration; preserve deletion/revocation state |
| Content/rubric snapshot | Inspect publication manifest, reviewer records, deterministic item validator and source pointers | Missing/unreviewed/invalid template blocks specific action; teacher can retain a manual next step without fabricated content | Publish replacement snapshot/template; existing attempts keep original content, dependent new work revalidates |
| Workbook/print library | Pinned versions, minimal failing synthetic artifact, independent readback/visual inspection | Generation failure does not emit successful export audit; preserve approved snapshot and offer retry | Keep canonical row/content data independent of library; replace renderer and rerun artifact parity |
| Required trained inference | Adapter schema, model/prompt/version, timeout and token/latency telemetry; synthetic payload reproduction | Declared deterministic fallback; invalid claims rejected; no approval side effects | Disable flag, keep prior evaluated version; same frozen test set before replacement |
| Required real identity | Session and authorization traces without secrets, membership/grant audit, provider health | Deny unauthenticated actions; retained unsent edits where safe; no emergency bypass to global teacher | Standard identity adapter, stable internal user IDs, revoke sessions during migration |

For required vendor/slow inference jobs, PostgreSQL job table fields must include owner scope, operation key, payload reference/hash, state, attempt count, run-after, lease owner/expiry, heartbeat, result reference and safe error code. Claim/lease in a short transaction, compute outside the lock, then publish once using idempotent domain commands. Lease expiry recovers work; max attempts leads to a visible failed state/manual fallback. A worker retry must not create a second evidence event or export manifest. Apply scope and source freshness again when publishing, since access/evidence can change while a job runs.

## Risk register

Likelihood estimates are planning judgments, not measured probabilities. Owners are assumed roles until assigned.

| Risk | Likelihood / impact | Early signal | Mitigation and trigger | Owner / record |
| --- | --- | --- | --- | --- |
| Customer input preparation outweighs benefit | High / concept invalid | Manual coding/CSV cleanup takes longer than group/reporting work saved | Measure full task; choose a school-native adapter or simpler capture; rescope before graph expansion | Product, paired task record |
| Evidence is semantically weaker than its badge | High / severe trust loss | Generic progress wording, mismatched concept or unconstrained edit | Typed facts + canonical clauses + independent rendered-text evaluation; block MVC on one critical escape | Backend, E06/E07 |
| Wrong learner/session context | High in current code / severe | Reused global latest object or stale response | Scoped APIs/cache keys, action IDs, two-user and rapid-switch tests; block demo | Frontend/backend, E03 |
| Curriculum dependency or activity is wrong | Medium / severe instructional harm | Reviewer disagreement, missing chemistry data, wrong unit/key | Small original slice, two qualified reviews, explicit unresolved items; do not present unreviewed content as ready | Curriculum owner, content manifest |
| “Team handoff” adds work rather than solving it | Medium / high concept risk | Teachers need explanation, ignore inbox, or work solo | Task-based UAT; simplify to personal follow-up if justified | Product, C2 task report |
| Technical demo confused with live authorization | Medium / severe | Real roster pasted into “demo,” open shared port, confidence in a static NO-GO badge | Isolated synthetic tenant, real identity/scope policy and enforced purpose gate; separate approved live environment/process | Technical lead, launch config/gate |
| Import/retry changes counts | High in current code / high | Same logical attempt imported twice; inconsistent heatmap | Canonical result identity, transaction fault/concurrency checks, projection parity | Backend, E01/E02 |
| Source correction leaves approved output stale | Medium / high | Export survives corrected/deleted source | Dependency links, transactional invalidation, approval/download revalidation; replacement export warning | Backend, E08 |
| Weak evaluation gives false confidence | High in current code / high | Only helper flags or tiny tuned examples pass | Exercise actual API/rendered output; held-out examples, independent teacher labels, actual outcome studies and negative controls | QA/evaluation lead, E01–E19 |
| Scope expansion delays useful concept | High / medium-high | Extra units/vendors, OCR or graph editor consumes required training/verification capacity | Protect C1–C6 and all A1–A6; cut convenience work and re-estimate external dependencies | Product/technical lead, milestone review |
| Reviewers or blank templates unavailable | Medium / high | No content signoff or exact file sample at M0/M3 | Use explicitly labeled internal draft/example profile; retain external-validation blocker; never invent review | Product + curriculum owner |
| Shared/demo process loses state | Medium / medium | Interrupted write, replays inflate count, data disappears after restart | Versioned seed, transaction/retry contract, restore and exact-state checks | Technical lead, E11 |

## Mandatory MVC deployment and live-study prerequisites

These workstreams are included in T23–T25 and the A4/A5 gate. They must be verified before authorized field use and final MVC acceptance. Writing this plan does not itself authorize real student data, deployment, vendor writes or external agreements.

1. **Deployment and identity:** approved host/region, TLS, real identity provider, session lifecycle, MFA for privileged roles, per-class permissions, explicit teaching-team sharing, least-privilege admin/support access, isolated staging, build/config provenance and incident owner.
2. **PostgreSQL migration:** complete school-owned scope model and composite FKs, separate runtime/migration roles, application authorization plus RLS, encrypted backups and restoration. Runtime role must not own tables or have superuser/BYPASSRLS privileges; use appropriate `USING`/`WITH CHECK` policies and transaction-local tenant context. Pool-reuse tests prove tenant context never leaks across requests. PostgreSQL documents default-deny behavior and owner/superuser bypasses; RLS is not a replacement for class-level policy. [PostgreSQL row-security documentation](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).
3. **Migration and recovery:** export schema-versioned logical data from a backup/snapshot; validate IDs, foreign keys, revision chains, source counts and business queries; run a rehearsal migration into an empty target; compare result/claim/export oracles; switch only after verification. Retain the prior environment read-only for rollback. Do not dual-write without a separate consistency design. Restore tests include deletion/revocation records so restored backups do not silently re-enable revoked content.
4. **Data lifecycle:** school-approved purpose, collection/minimization, retention, correction/deletion, export/offboarding, backup retention and eventual erasure, field/object encryption and managed-key ownership/rotation/recovery, content-free observability, time-bounded audited support, and incident procedure. Name search versus encrypted lookup is a deliberate design tradeoff; do not promise substring search over encrypted fields by keeping a hidden plaintext column.
5. **Governance:** qualified school/privacy/legal owners review the exact product functions and current applicable law, child-data requirements, controller/processor roles, agreements, notices/consent where needed, AI classification and any resulting duties, subprocessors/transfers, content rights and official-record boundary. Record dated decisions against the frozen deployment. Teacher approval or local hosting alone does not settle classification or lawfulness.
6. **Operations and trained inference:** run on actual intended concurrency/hardware, benchmark queue/latency/cost, test deletion/restore/model rollback, approve any external endpoint and data path, cap per-request tokens/cost, and preserve deterministic/manual paths. Audio/photo remain independent feature gates.

The accepted MVC deployment includes real access control, separate synthetic and authorized study tenants, protected reset, origin/CSRF/session controls, bounded uploads and cleanup. Moving the localhost server behind a URL is insufficient. T23/T24 budget this work; school/vendor/region requirements are resolved at G0, not deferred until after acceptance.

## Customer and operational cost discovery

Record cost per demonstrated/approved workflow, including source preparation, teacher corrections, curriculum maintenance, support and onboarding. Include actual model-training/serving and vendor-operation costs. Log model/checkpoint, hardware time or endpoint units/tokens as applicable, latency, retries, accepted/rejected suggestions and workload; use verified infrastructure/provider pricing at decision time. Hosting, annotation, curriculum and staff time remain material even with local inference. Do not invent a VND/student price from the concept demo.

For buyer validation, ask about current workflow frequency and cost, who approves procurement, what the administrator must reformat, what evidence would justify a trial, and what annual maintenance/support is expected. A next-step record has owner, dates, classes/teachers, intended metric, data authorization dependency and an explicit continuation decision. A paid pilot can be proposed later; payment or efficacy is not presumed.

## Decisions needing school input, with usable defaults

| Unknown | MVC default | Decision deadline / blocking consequence |
| --- | --- | --- |
| Exact chemistry unit, grade/pacing and source edition | Original narrow examples, labeled content draft until reviewed | M0–M3; no external content-ready claim without review |
| School's actual scored-result vocabulary | Versioned synthetic profile from document 04 | M0; baseline must include any manual conversion; rescope input if costly |
| Export columns/limits and vendor interface | Select one actual school-supported vendor contract; example profile is development-only | G0 interface selection; A3 requires actual destination receipt/readback and school acceptance |
| Who shares a class and what a handoff contains | Seeded KHTN→Math scope and in-app check assignment | M0 customer tasks; simplify if not valuable |
| Trained-model backbone and dataset | Supervised Vietnamese concept-relevance model; deterministic claim renderer | A1 is mandatory; select objective/backbone/data at T18 and pass training/deployment gates before acceptance |
| Exact deployment/identity/region | Approved production-shaped deployment and real authenticated accounts | G0 design; actual controls/security/legal evidence required before live study |
| Effectiveness/time study sample and buyer interest | Prespecified protocols, power/precision planning and real matched measurements | A2/A6 required before G4; commercial continuation recorded separately |

## Source notes and freshness

This review checked a small set of primary sources on 5 September 2026 for decisions it directly relies on. It did not revalidate every legal/model/vendor statement in the 1,238-line source plan. Avoid copying those statements into a sales deck as newly verified facts.

| Source checked | What it supports | Limit on interpretation |
| --- | --- | --- |
| [Python `http.server`](https://docs.python.org/3/library/http.server.html) | Standard-library server has only basic security checks and is not recommended for production | Does not prove that a replacement framework is secure |
| [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) | Policy behavior, default deny and privileged/owner bypass | Actual deployment requires version-pinned tests and application/class policy |
| [OWASP CSV injection](https://owasp.org/www-community/attacks/CSV_Injection) | Spreadsheet formula interpretation is a distinct export risk | The chosen profile/consumer needs round-trip testing; quoting alone is insufficient |
| [Official record: Circular 70/2026/TT-BGDĐT](https://vanban.chinhphu.vn/?classid=1&docid=219275&pageid=27160) | Listing confirms issue date 22 August 2026 and effective date 8 October 2026 | Metadata check only; the circular is not yet effective on this plan date, and this review does not certify an export schema or compliance |
| [Official record: Decree 142/2026/NĐ-CP](https://vanban.chinhphu.vn/?docid=218029&orggroupid=2&pageid=27160) | Listing identifies AI-law implementing decree issued 30 April 2026, effective 1 May 2026 | Metadata check only; applicability/classification must be determined from the text and exact deployment by the responsible adviser |

Start applicability, agreements, vendor access and study-authorization work alongside core development. Synthetic engineering tests can proceed while this work runs, but real processing and final acceptance require the corresponding gates. No deployment, teacher contact, vendor connection, training, field study or legal approval was performed by this documentation revision.
