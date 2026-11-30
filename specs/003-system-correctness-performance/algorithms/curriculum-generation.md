# Curriculum and lesson generation algorithms

Status: proposed algorithm contract. “Generating curriculum” has three distinct implementation paths here: draft ontology/standards alignment, deterministic lesson assembly, and source-grounded library question generation. None is currently trained by ml/train.py or ml/train_embedding.py. This plan covers all three and keeps their admission gates separate.

## 1. Current paths and findings

- `scripts/build_curriculum_ontology_draft.py:45–120` joins official units to existing labels and predefined missing descriptions, preserving legacy IDs and marking every draft training-ineligible/pending review. This is vocabulary alignment, not learned curriculum synthesis. `scripts/admit_curriculum_ontology.py:112–142` already verifies reviewer authority, content hashes, decisions, source evidence and timestamps; reuse that standard rather than starting a weaker parallel approval path.
- `domain/lesson_curriculum.py:16–63` validates required keys, duplicate claim IDs, claim kind, digest length and source references, then checks only reviewer-record count≥2 at publication. A64-character non-hex claim digest was accepted in this turn's direct validation probe. Source-record presence is not proof of scientific entailment or independent reviewers.
- `application/lesson_provider.py:97–173` builds fixed45-minute5E or90-minuteGagné activities using the first claim, generic tier text and generic equipment. `default_generate` always calls the template builder; it does not dispatch a trained generative model. The output needs honest TEMPLATE provenance.
- `domain/pedagogy_engine.py:13–103` validates totals, stage-name coverage, tiers and coarse grouping. It does not verify each factual sentence against claims, distinguish fake tier labels from real cognitive demands, or enforce full activity dependency ordering. A typed lesson with an unsupported nuclear-reaction assertion passed direct validation this turn.
- `library/grounding.py` is intentionally conservative local cloze reconstruction, with exact citation/version/hash/location checks. External library generation uses separate GENERATE/MAP/VERIFY operations and saved-verdict fingerprinting in `library/semantic.py` and `library/questions.py`. These are useful existing controls; library verification is not automatically applied to lesson generation. A separate model verifier is still probabilistic, even when generation and verification are separate calls.

## 2. Canonical curriculum intermediate representation

Introduce a versioned CurriculumIR adapter from existing admitted content packets/ontology; preserve canonical source IDs rather than merging different catalogues by similar titles. Fields:

```
packet_version/hash, source_snapshot_manifest, review_admission_id,
concepts{id, grade/domain, standards, prerequisites},
claims{id, canonical_text/hash, kind, source_id/version/hash, locators},
outcomes{id, concept_ids, demand, evidence_requirements},
misconceptions{id, incorrect_claim, corrective_claim_ids},
activities{id, prerequisites, outcomes, pattern, duration_bounds,
           observation_mode, resource_requirements, safety_claim_ids},
assessment_bindings{outcome_id, question/rubric/version, criterion_ids}
```

Admission sequence: strict closed schema/type/bounds → unique IDs → actual canonical SHA256 equality → exact source version/locator/span integrity → all referenced IDs exist → allowed concept/grade/outcome domain → prerequisite graph acyclic (or explicit reviewed co-requisite group) → required source/safety coverage → independently authorized reviews bound to exact IR hash. Missing source/edge/annotation yields explicit incomplete/unreviewed status. Two duplicate, expired or self-authored review records cannot satisfy independence. Publication transaction binds admitted hash and validity; no client-supplied reviewed=true.

Library citation integrity proves provenance, not the truth of a book or entailment of a new sentence. Scientific review distinguishes asserted fact, allowed paraphrase, derived calculation and instruction. Every derived calculation records inputs, units, rule and result; safety procedures require approved claim IDs. Do not fabricate prerequisite edges or complete missing curriculum from model priors.

## 3. Unit sequencing and source selection

For an optional multi-lesson curriculum sequence, select target outcomes and compute prerequisite closure from admitted directed edges (prerequisite→dependent). Kahn topological ordering with stable (grade, concept_id) tie break yields O(V+E), with a heap adding O(V log V) if that tie rule is implemented by heap. A cycle returns the implicated IDs/edges for review; no arbitrary ordering. Known teacher-confirmed prerequisites may be marked already satisfied, but missing evidence does not delete an edge. CurriculumIR is shared with existing graph diagnosis through explicit version/ID mapping.

Construct a bounded source packet from authorized immutable passages. Eligibility filters (tenant/right/status/version/grade/source selection) precede ranking. Rank candidates with existing lexical/frozen-embedding/RRF baselines; retrieval score is never source support. Coverage selection uses the universe U of mandatory claim/outcome/safety IDs. First reserve exact indispensable source spans; if they exceed the token budget, fail with uncovered IDs or partition the task. For optional spans choose highest uncovered weighted-coverage per token, then stable source/locator/ID. This deterministic greedy set-cover heuristic is not claimed globally optimal; compare it to exhaustive optimum on small fixtures and report missing coverage=0 as a hard condition. Avoid letting irrelevant high-score passages crowd out required safety evidence.

Snapshot includes ordered passage IDs, canonical hashes, tokenization/budget version and truncation boundaries. Never cut a formula/unit/safety caveat mid-span; retrieve a complete smaller source unit or mark insufficient. No training eligibility is inferred from permission to display/generate from a passage.

## 4. PRE selection becomes an execution compiler

Keep exact six-candidate feasibility and integer utility. For candidate c, hard feasibility is the conjunction of admitted method, minimum time, movement/layout, observation support, grouping feasibility and resource inequalities:

```
required(r,c) = per_group_quantity(r,c) * applicable_group_count(c)
               + whole_class_quantity(r,c)
feasible(c) iff every required(r,c) <= available(r,selected_context)
U(c) = 35*M(c) + 30*C(c) + 20*T(c) + 15*E(c)  # current v1
choice = min(feasible candidates, key=(-U, transition_minutes, candidate_id))
```

Versioned factor tables define M/C/T/E in0..4; utility0..400 is not a probability or grade. Primary A400 and fallback B370 in the frozen example remain v1 replay controls. Fallback removes the declared resource from a deep-copied context, excludes primary and re-runs feasibility/ranking. Do not select yesterday's runner-up.

Compile the selected record/choice into SelectedExecutionSpec BEFORE constructing text. Select the fallback context for FALLBACK, not primary. Explicitly bind phases, observation mode (student lab/teacher demo/simulation/worked example), activity graph, per-activity groups/roles, exact quantities, period assignments, durations, safety/source claims and allowed tier operators. Content generator cannot change these fields. The final validator independently derives executed resource/group/time totals from actual activities and compares them with the spec. Metadata-only matching fails.

## 5. Scheduling algorithm

For each period p, solve integer minutes d_i with locked values, reviewed lower/upper bounds l_i/u_i and sum d_i=45. Bounds already include setup+transition+cleanup; instructional core cannot consume that overhead twice. Activity prerequisite order and required stages must hold within/across periods. Outside-class activities do not contribute to45.

Use a deterministic bounded dynamic program for a fixed ordered activity list:

```
DP[i,b] = minimum sum_{j<=i} w_j*(d_j-preferred_j)^2
          satisfying reviewed bounds, locked values and sum d_j=b
transition over allowed integer d_i; tie-break lexicographic duration vector
```

Complexity O(A*B*D), B=45 per period and D≤45; exact and bounded for current≤18 activities. If period assignment is not fixed, enumerate only reviewed template assignments rather than silently relocating prerequisite-critical work. Empty feasible set returns422 with locked/minimum conflicts and unchanged revision. A reviewable preferred vector for the existing Explore15 fixture is[5,15,9,9,7]; default weights and preferred-vector derivation must be versioned and frozen. Do not claim equal division yields that vector. New90-minute schedule verifies both periods independently.

## 6. Content, differentiation and assessment compilation

Stage compiler uses reviewed operator templates. An observation stage references an actual admitted observation/procedure; a worked example contains a correct step sequence and grounded result; recall requires a response without copying displayed text; transfer changes context while preserving target concept. For each activity bind objective→task→expected product→criterion→source/evidence. Tier1 adds scaffold/hints, Tier2 removes support for the same target, Tier3 requires an admitted transfer/reasoning demand. Labels alone cannot certify cognitive demand; difficulty and support are different axes.

Deterministic template mode uses reviewed wording and exact bindings. Optional provider mode may propose phrasing only in allowed text fields, with immutable execution constraints outside its writable schema. Preserve GENERATE and VERIFY receipts and content/source/prompt/model hashes, bounded token/attempt budgets, no tools/arbitrary URLs. Model schema validity is only the first gate. Parse generated claims into typed claim bindings; exact quotes and verified calculations get deterministic checks, paraphrases require evidence-support assessment plus human science review. Unsupported or contradicted claims become a rejected draft with structured reason, not an automatic invented replacement.

Separate validation stages: transport schema; structural/timing/role/resource invariants; source integrity; scientific consistency/units/equations/safety; cognitive-demand and assessment alignment; reviewer authorization. A verifier cannot mark its own ungrounded statement true. One bounded repair proposal may use precise rejected fields against the same frozen sources; it cannot change facts, resources or policy. Freeze the final output hash and rerun all gates. Exhausted repair/timeout returns NEEDS_REVIEW or failed draft without replacing an approved parent.

Use one canonical LessonProjection for editor/preview/teaching/CV5512/DOCX/PDF. All scientifically substantive fields, source locators, tier evidence, selected groups/resources and reasons survive the projection. A figure should reference a reviewed asset/structured plot definition; AI image generation cannot supply scientific evidence.

## 7. Competitive evaluation and fixtures

Adversarial packet/lesson cases: malformed digest, correct-looking but wrong hash, duplicate reviewer, unknown source, source replacement/revocation, cyclic prerequisites, excluded grade/concept, fabricated claim/answer/safety step, impossible kit count, wrong observation modality, reordered prerequisite, extra minutes, taxonomy labels pasted on identical tasks, false distractor presented as source fact, incorrect units, two equally correct MCQ choices and unsupported paraphrase. Positive controls preserve exact approved source and full selected execution.

Engineering acceptance: zero unsupported mandatory claims/resources on fixtures; complete source/standard/assessment coverage; exact time/seat conservation; deterministic same-input compiler output; honest partial/unknown states. Educational acceptance separately uses independently reviewed lessons and teacher correction burden. Do not force every real lesson to cover all Bloom levels merely because current synthetic tests require global label coverage; catalogue templates must state which demand coverage is pedagogically appropriate, with review before changing the old rule.

End-to-end verification starts with raw admitted packet events and API source selection, runs owned app+worker, then validates rendered teaching activities and independently parsed artifacts. Pure structural probes from this review cannot close those gates.
