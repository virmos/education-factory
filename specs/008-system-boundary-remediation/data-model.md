# Proposed data model and field contracts

Additive conceptual schema; allocate concrete migration identifiers during T003. Use composite tenant foreign keys and existing RLS conventions on every added table. Tenant is derived from authenticated context, never trusted from request JSON. Durable authority events remain append-only.

| Entity / field | Stored type and unit | Mutability / relationships | Display and post-back |
|---|---|---|---|
| criterion mapping: criterion_id, concept_id, mapping_version | stable text IDs; integer version | immutable within published rubric; reviewed FK into the active canonical concept version (a source namespace uses the explicit taxonomy crosswalk) | scoped picker label; posts IDs+expected version, invalid own ID422, foreign403 |
| taxonomy crosswalk: source_namespace, source_concept_id, crosswalk_version, concept_id, mapping_version, status | scoped text IDs; integer revisions | owner-reviewed `PENDING` → `ACTIVE`/`RETIRED`; one active row per source identifier; target version must remain active | curriculum-owner review shows source and canonical IDs, target version, reviewer and reason; unmapped source stays visible |
| criterion observation: source_id, criterion_id, concept_id, authority_revision | UUID/text/integer tuple; unique tenant+source+criterion+concept+revision | append only; effective view excludes revoked/superseded, groups source per concept | quote+state+source link, read-only; no client eligibility flag |
| score_ticks/max_ticks/tick_scale | integers; points=ticks/tick_scale | bound to rubric version, no binary floating rounding authority; exact allowed ticks | localized points; correction posts integer ticks, range/sum mismatch422 |
| error_kind | SLIP/CONCEPTUAL/AMBIGUOUS/UNCLASSIFIED enum | proposed then teacher-reviewed; no automatic penalty override | localized explanation; teacher can review with revision, never claims calibrated probability |
| evidence_quote/anchor | UTF-8 text and half-open Unicode codepoint offsets [start,end) in frozen answer | immutable per proposal; validate slice exactly; adapter converts existing byte offsets explicitly | highlighted exact substring; never post browser DOM offsets as storage authority |
| provenance/effective_validity | source enum plus reviewed/invalid status | origin immutable; human replacement creates new effective revision | reason shown; only authorized full regrade changes validity |
| assignment published_snapshot | JSONB immutable version/hash, question/rubric/choices/key/mapping | private answer key in grading snapshot; learner projection allowlist omits key | type+ordered choices; choice ID post-back; text has separate validation |
| assignment membership | tenant+assignment+learner unique composite FK | fixed at publish, changes require audited revision and revoke affected open attempts | teacher selection posts authorized learner IDs; learners cannot alter |
| start_at/end_at/attempt_started_at/allowed_seconds | timestamptz UTC / nullable integer seconds>0 | assignment config frozen per attempt; start time assigned server once | local clock display; API ISO8601 offsets normalized UTC; no student time post-back |
| graph guard | tenant PK, active_revision bigint, state VALID/QUARANTINED | serializable writer increments revision once per successful replacement | status/version read-only; editor posts expected_revision |
| prerequisite edge | tenant, concept_id, prerequisite_id; source document+review revision | concept→prerequisite in SQL; import prereq→dependent requires explicit adapter | calendar learning dependency, scoped IDs, never inferred from equation |
| graph revision snapshot | tenant+revision PK, canonical edge/concept hash, review provenance | immutable audit snapshot; active table one graph per tenant initially | active/historical badges; historical revisions not actionable |
| equation | tenant+equation_id+version, expression, source/ref, review status | no prerequisite FK semantics; version immutable after review | formula display; review form posts expression and participant IDs |
| equation participant | equation composite FK, variable_symbol, concept_id, quantity_kind, unit | many participants; validated declared units, no evaluation via executable Python | bidirectional formula exploration; never enters DAG traversal |
| recommendation candidate | source manifest, policy/mapping/graph versions, state | proposed→reviewed→applied or STALE; recheck on action | current/stale badge; post ID+expected revision, stale409 |
| projection / export receipt | authority_revision, applied_revision, manifest hash, state | pending→current or failed/stale; compare at publish/download | status/poll/retry, no client-supplied current flag |
| boundary feature activation | tenant-scoped diagnostics/recommendation/import switches, release manifest hash, activation and deactivation timestamps | maintenance-only enable after a qualified manifest; rollback clears serving switches and retains audit, attempts, jobs, snapshots and DAG guards | no client-supplied activation flag; disabled state is explicit and retryable |

## State conservation

Correction supersedes an effective revision; retraction removes its contribution without deleting audit. Any candidate/artifact bound to old sources becomes stale. Atomic event+outbox commit is the only authority transition. Projection retries upsert by consumer/event identity and compare revisions; a late older event cannot overwrite newer state. SQL summary and replay must yield identical admitted source inventories, not merely equal rounded totals.

A one-answer multi-criterion result can contribute chemistry and arithmetic observations. For multiple criteria mapped to the same concept, aggregate within source with total earned/max ticks before evidence-window admission; count one independent submission, preventing manufactured corroboration. Full teacher regrade must cover every criterion, preserve or replace grounded explanation explicitly, and mark unavailable evidence as such. Incomplete regrade remains ineligible.

## Migration invariants

Preserve existing question.concept_id for discovery compatibility; criterion mapping is optional for legacy data and mandatory for new diagnostic-enabled publication. Do not rewrite historic grades to make current projections agree. Record discrepancy report, teacher allocation and replacement revision. Snapshot backfill requires recoverable historical versions; missing lineage blocks new attempts instead of selecting today's rubric. Equation imports and graph activation each carry provenance; uncertain reciprocal legacy edges remain quarantined for review.

The current question model remains one-to-one at `questions.concept_id`. An
integrated KHTN question may therefore keep one primary navigation concept
while its reviewed criteria point to different canonical concepts (or source
IDs resolved through the crosswalk). A future `question_concepts` join is only
needed if question-level multi-concept navigation becomes a separate product
requirement; criterion evidence does not infer that relationship.
