# Research and architecture decisions

Status: Proposed decisions for Draft009. Primary specialist: `architecture-decisions`, confidence high. Artifact: upgrade plan. Phase: design. Rationale: the core question concerns where semantic proposal power ends and accountable educational decisions begin. Owner roles below are proposed responsibilities, not appointed people.

## D-001 — Separate proposal, validation, authority and explanation

**Forces:** open-ended answers and teaching strategies require flexible interpretation; school-facing grades and histories require stable authority and traceability. Exact citations can be checked mechanically, but semantic entailment cannot be guaranteed by string matching.

**Decision:** persist model proposals separately from validation findings and effective teacher decisions. The explanation joins them with explicit labels. Models cannot directly write grades, graph prerequisites, permissions or publication state.

| Alternative | Decision / consequences |
|---|---|
| Keep rules as the universal semantic judge | Retains simple replay, but limits nuanced partial credit and candidate diversity; keep only as baseline/fallback where appropriate. |
| Unconstrained model decides and explains everything | More freedom but unverifiable authority and fragile data boundaries; reject for publication. May serve as an offline, de-identified capability comparator with strict I/O/security controls. |
| Evidence-grounded proposals plus validation and teacher publication | Chosen; preserves semantic latitude and traceability. Costs additional versioned records, evaluation and review UX. |
| Fine-tune the local scorer before qualifying external models | Defer; local data rights, authentic labels and quality advantage must justify ongoing training/serving cost. Keep local model as a comparison arm. |

Positive: accountable score arithmetic, reusable providers, broader semantic candidate space. Negative: semantic disagreements remain unresolved until evaluated or reviewed; storage and orchestration grow. Reversal: criterion routing flags allow old paths for new jobs; immutable historical records remain readable. Reconsider if external quality adds no teacher-adjusted value at the cost/latency budget. Owner: assessment/backend lead with education reviewer.

## D-002 — Separate hard constraints from preferences

Safety, permissions, published objectives, maximum marks, source validity, deadlines and available resources are hard constraints. Framework choice, wording, analogy, activity structure and support strategy are preferences or proposals unless explicitly locked by the teacher. A score weight is not a scientific fact.

The model may propose up to three alternatives and explain tradeoffs; deterministic code evaluates feasibility; the teacher chooses. A proposed new strategy is not automatically a curriculum or policy update. Alternatives: only six fixed strategies (too narrow), or unconstrained planner (unsafe); preserve existing six as reliable fallback candidates. Undo cost: low if candidate proposals are additive; higher if public enum contracts are changed without versioning. Trigger to revise: candidate novelty does not improve blind teacher ratings or creates excessive review effort.

## D-003 — Reuse the modular application and durable worker

Keep FastAPI, PostgreSQL, existing API/application/domain/persistence boundaries and outbox workers. Add a provider gateway core and operation adapters, not a new agent platform or microservice fleet. Scoring and generation remain asynchronous; reads and teacher decisions remain short request/response transactions. Optional progress streaming can supplement durable polling later; it cannot replace persisted status.

Batch model calls within one frozen tenant-scoped packet to reduce overhead; never combine tenants or let batch failure discard committed siblings. Distribution is reconsidered only after measured provider concurrency/CPU/OCR isolation needs. PostgreSQL remains effective-decision authority; object storage remains the appropriate boundary for large source artifacts. This avoids dual grading databases at the cost of continued shared database capacity planning.

## D-004 — Record uncertainty and keep auto-promotion out of scope

Keep temperature 0.0 for scoring to satisfy current constitution. Require compatible providers; a model that cannot honor it is excluded from scoring until an explicit constitutional amendment, not silently accommodated. Lesson creativity may use an independently versioned sampling policy, but acceptance gates still apply.

Generated reasoning is a justification proposal, not a faithful mental trace. Empirical calibration belongs to a separate versioned artifact, bound to operation, language, rubric family and model/prompt version. Never interpret model self-confidence or current PRE heuristic utility as a probability. No new automated final-grade promotion is introduced.

## D-005 — Preserve school-use and data boundaries

Use admitted synthetic data for mechanics, authorized authentic data for educational qualification. No provider calls with learner data until purpose, payload minimization, school authorization and provider retention conditions are established for that deployment. Constitutional legal citations are existing project policy, not newly verified legal advice. Legal applicability review is an explicit rollout dependency.

## D-006 — Evaluate constraints through controlled ablation

Compare fixed model/prompt/input manifests with and without each semantic restriction. Retain access control, data minimization and publication isolation in every arm. Measure exact rubric agreement, severe error, unsupported diagnosis, citation support, review load, coverage, latency and fully loaded cost. Do not equate a schema-valid result with a correct result or allow an all-abstaining system to win on accuracy alone.

## Research sources and limits

Current repository source and the fresh dispatch characterization support the system findings. The following primary sources informed design, not educational validation:

- [Anthropic explanation faithfulness research](https://www.anthropic.com/news/measuring-faithfulness-in-chain-of-thought-reasoning): stated reasoning can diverge from the actual reasons for a model's answer. This motivates evidence/decision provenance rather than claims of internal transparency.
- [Anthropic evaluation guidance](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents): evaluate complete trajectories and combine complementary evaluation layers. Our inference is to preserve real worker/browser/artifact checks alongside model quality tests.
- Current competitor sources and bounded claims are in [system-review.md](system-review.md). Features and plan entitlements can change; freeze dates and exact tasks for hands-on comparisons.

No unresolved choice blocks writing this plan. The starting segment, staffing estimates and performance targets are explicit proposed defaults. Actual procurement, provider compatibility, school appointments, authorized data and outcome evidence are execution dependencies; they are not silently assumed available.
