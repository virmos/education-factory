# MVC architecture and demo review — 5 September 2026

The modular application is the right foundation for the local demonstration. Keep the teacher-controlled sequence: teacher-scored input → observed pattern → check → reviewed result → source-linked comment → approved export. The current review improves presentation and verification reliability. It does not change the mandatory A1–A6 acceptance contract.

**Review scope:** current local source, fresh disposable-database tests and loopback browser rehearsals. **Primary review:** production-readiness-review, high confidence, advisory local demo readiness. The requested artifact is a review and improved demonstration; the dominant surface is end-to-end delivery correctness before presentation.

## Supervisor findings and decisions

| Finding | Evidence / consequence | Action |
| --- | --- | --- |
| Readiness could report success after an exception | Three fail-first cases simulated unavailable or malformed API responses after valid fixture checks; all incorrectly returned ready | Readiness now requires no recorded error. Regression and live positive control are in the current run |
| Rehearsals wrote into a historical evidence directory | Routed commands omitted artifact flags; script defaults pointed at implementation-01 | Each command now owns a unique directory under its run; output files are hashed and executed arguments are recorded |
| Verification did not bind success to unchanged source | Routing hash alone omitted app, script, fixture and migration changes during execution | Runner records the source manifest before checks and rejects overall success if it changes; wrong-behavior regression included |
| Concurrent temporary database migrations raced | Full suite initially had seven setup errors; separate four-database regression reproduced PostgreSQL `tuple concurrently updated` | Local role setup takes a common maintenance-database lock; per-database schema migration remains independently locked |
| Product journey was buried below roster and operational metrics | Fresh browser inspection showed one navigation item and a long page containing separate tools | Added five keyboard-accessible task links, meaningful teacher-facing explanations and moved metrics after the teacher workflow |
| Filename markup entered the DOM | A fresh upload using a markup-shaped filename produced injected formatting elements | Escape filename rendering; the full 164-row browser regression now rejects injected elements |
| Full import browser route relied on history | The original E01 command list reran API checks but omitted the browser preview/correction/commit corpus | Added a disposable-database browser rehearsal covering all 164 rows, confirmation, commit/readback, replay and roster control |
| Planning language was stale | The MVC index still described the implementation as unchanged by documentation work | Added current implementation/review pointers while preserving the historical specification and A1–A6 requirements |

Failed evidence is retained under `evidence/codex-review-20260905-2022/`. The initial routed run is diagnostic because source/routing changed during investigation. Use only the final run linked in `run.json` for the resulting source state.

## Architecture assessment

```mermaid
flowchart LR
  UI[Scoped teacher workspace] --> API[Typed API and session policy]
  API --> D[Evidence, instruction, collaboration, reporting]
  D --> PG[(PostgreSQL with scoped runtime roles)]
  API --> AI[Bounded concept suggestion adapter]
  PG --> W[Leased export and delivery worker]
  W --> F[CSV and XLSX artifacts]
  W --> V[Local synthetic receipt and readback]
```

The domain modules are small and separated by responsibility. Immutable revisions, explicit expected versions, approval checks, canonical comment compilation and scoped database transactions address the most costly correctness risks. The worker rechecks authorization and source validity around rendering; lease fencing prevents an old worker from publishing after reassignment. Model suggestions remain outside evidence approval authority. Keep these decisions.

The browser, application, worker, database and local storage share one host failure domain. Local restore/restart rehearsal is appropriate evidence for this demonstration; it is not independent availability, production disaster recovery or measured capacity. The bounded inference adapter and manual fallback keep the teacher workflow usable when the experimental service is absent. There is no demonstrated authorized external vendor dependency in the local release.

The export transport dependency identified in this review has now been removed:
`src/khtn/application/exports.py` owns the shared export contracts, selection
validation, preparation, publication and manifest readback. Both API handlers and
the worker call that service. A boundary regression rejects API/framework imports
in the application package or worker. Transaction ownership remains with callers;
rendering stays between transactions and publication revalidates the selections.
Fresh verification is recorded in
[the export-service run](../../evidence/codex-review-20260905-export-service/run.json).
The compressed frontend functions still warrant gradual extraction around tested
scope transitions; a framework rewrite has no demonstrated benefit here.

## Readiness and operating boundary

| Dimension | Local demo decision | School release boundary |
| --- | --- | --- |
| Architecture / integrity | Verify current mapped browser, domain and artifact routes | Preserve exact-build gate and approved release configuration |
| Responsibility | Presenter starts/stops only the labeled local app; engineering owns rehearsal and recovery | Named school/product operator, deployment owner and responder are still missing |
| Runtime / availability | One loopback host, synthetic records, recoverable local state; no availability promise | Production health, capacity, TLS/identity, alerting and incident exercises require the actual deployment |
| Safe change / recovery | Unique evidence directories; checksummed migrations; disposable restore and lease interruption | Production backup/deletion/restore evidence and rollback owner required before live use |
| Access / security | Scoped session and denial controls demonstrated locally | Independent assessment and release-qualified operational controls remain A4 blockers |
| AI / outcomes / vendor | Experimental/manual inference; synthetic receiver; no measured benefit claims | A1, A2, A3 and A6 require their actual data, studies and integration evidence |
| Legal / authorization | Fictional data and loopback operations only | A5 requires the designated reviewers and exact-purpose authorization |

Impact is bounded: no external service commitment, no customer-critical operation, fictional rather than real learner records, persistent local demo state, one-host blast radius. No acceptance exception was granted. External requirements have no invented due dates or reviewers: they are due before G1/G2 real-data use and G4 acceptance as defined by the existing roadmap.

For a presentation, the presenter owns launch and local restart; the engineer investigating a failed rehearsal owns diagnostic capture. Watch the full twelve-minute journey. Abort the live sequence on wrong-learner state, stale output accepted, an unexpected write failure, or mismatched artifact/readback. Preserve request ID and state; use screenshots only as a labeled presentation fallback. Do not reset the persistent database to conceal a failure. Re-run preflight after any restart; repeat affected routes after a source/configuration change.

## Competitive demonstration

The plausible wedge is **turning existing teacher evidence into an inspectable next lesson and an approved report in Vietnamese KHTN**. This is a positioning hypothesis, not proof that competitors lack provenance.

[MagicSchool's current educator page](https://www.magicschool.ai/magicschool) presents planning, differentiation, assessment, communication and integrations. [Formative's teacher page](https://www.formative.com/teachers) presents assessment, live response data, feedback and collaboration. Reviewed 5 September 2026; these are vendor capability descriptions, not independent efficacy evidence. Broad content generation, generic “AI saves time” language and a large feature menu are therefore weak demonstration differentiators.

Lead with a question a teacher can recognize: “Which pupils need a check before tomorrow's lesson, and which source justifies it?” Show the denominator and original result, a deliberately cautious candidate, a reviewed check, the separate follow-up and a source-linked clause. Correct a source and show that the old output becomes stale. That final contrast makes the integrity visible to a buyer.

Use the five-step workspace guide as navigation, not as a completion indicator. The guide never marks a step complete because it was clicked. Keep the class selector and every mutation's actual state authoritative. In a short buyer demo, show one coherent learner journey first; keep detailed import errors, scope denial, worker recovery and acceptance records available for questions.

Commercial validation remains explicit work: obtain authorized paired teacher tasks, retain preparation/rework/failures, judge output quality independently, and compare the complete workflow with the teacher's current process. The system must earn its savings and instructional claims. Do not substitute event counts or generated training examples for those outcomes.

## Next delivery decisions

1. Preserve the narrow unit and current modular application. Prioritize reviewed content and smooth workflow over more AI tools, OCR, units or infrastructure layers.
2. Before any school commitment, assign the still-missing school, vendor, curriculum/data, evaluation and deployment reviewers using the existing intake records. Establish rights-cleared data and prespecified held-out/field criteria before further model promotion claims.
3. Advance A1–A6 together under the controlling plan. A complete synthetic demo is a useful product conversation; an accepted MVC still needs all six real evidence records.

See [demo runbook](demo-rehearsal.md), [controlling MVC scope](../mvc/README.md), and [current run evidence](../../evidence/codex-review-20260905-2022/run.json) for commands and final results.
