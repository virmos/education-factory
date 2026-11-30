# ML review and Vietnamese school pilot decision — 6 September 2026

**Decision: keep teacher deployment blocked; proceed with partner preparation and original adult-authored curriculum cases.** No model has demonstrated competitive accuracy on independent teacher data. No school has agreed, no vendor has been selected, and no contact, recruitment, data collection or deployment occurred in this review.

Primary specialist: `ml-reliability-and-evaluation`, high confidence. This is an implementation/evaluation review of retrieval quality, generalization, capacity and teacher acceptance. Fresh technical evidence is in `evidence/codex-ml-school-review-20260906/`; historical model results below remain historical diagnostics.

## Algorithm and correctness

The architecture is appropriate for a small, explicit curriculum: BM25 lexical control; frozen E5 with cached query/passage embeddings; optional reviewed prototypes; equal-weight reciprocal-rank fusion; and an experimental encoder adapted against the full label catalog. A scope gate, selective threshold and bounded prediction set precede teacher review. This is observation-to-concept retrieval, not a validated diagnosis of student mastery or instructional effectiveness.

The training implementation uses masked mean pooling, normalized embeddings and E5 query/passage prefixes. The last two encoder layers are adapted; concepts are re-encoded during training because their encoder changes. A compact prototype training view is allowed, while serving may use the full view: record both catalog hashes and measure the difference rather than assuming parity. The current class caches concepts during inference, an appropriate choice for 43 labels.

`observation_contrastive_loss` optimizes `logsumexp(all/T) - logsumexp(positive/T) + log(number_of_positives)`. It rewards finding **any** positive. It does not allocate a uniform target across all positives, despite its previous docstring. The hard-negative hinge compares the hardest negative to the **best** positive. The no-match softplus is a smooth penalty, not a guaranteed cosine ceiling. The docstring now reflects the existing mathematics; weights and historical checkpoints were not changed. If every relevant concept must be retrieved, predeclare a separate supervised-contrastive uniform-positive ablation and measure all-positive recall; do not silently change the task objective.

Two conformal defects were reproduced with failing tests and corrected:

* An unattainable `ceil((n+1)*coverage)` order statistic was clamped to sample maximum. It now uses the augmented infinite bound, emits a JSON-safe rejected policy when no finite policy exists, and abstains even on future high scores. At 90% coverage at least 9 in-scope examples are needed merely to obtain a finite statistic; at 5% OOS allowance at least 19 OOS examples are needed. These are mathematical minima, not adequate study sizes. Zero OOS allowance cannot yield a finite distribution-free bound from a finite sample.
* The coverage statement now applies only to the unfiltered conformal set under exchangeability and independent calibration. Raising the threshold for OOS, suppressing large sets, and scope filtering do not inherit the nominal guarantee. OOS control remains empirically evaluated, including ties. The serving loader now rejects explicitly failed calibration even when a finite threshold is present; previously it discarded the failure status.

Standard split-conformal assumptions and the finite-sample construction are described in [Angelopoulos and Bates](https://arxiv.org/abs/2107.07511). This implementation's additional filtering requires separate measured coverage.

## Generalization and dataset findings

The fresh audit parses the current v4 JSONL: **1,200 generated rows**, 616 train / 206 dev / 378 test; 901 source-derived and 299 synthetic; no reviews. The source-derived label describes provenance, not human authorship. Source-page separation and near-duplicate checks help, but a shared generator, explicit topic terminology and split-dependent templates can still create shortcuts. Changing generator author names by split does not establish independent human authorship. Two literal author fields in different splits are not proof of independence.

The v1 evidence reports hard-negative E5 at 100% same-dev top-one and top-three, with grouped dev transfer at 100% selected top-one and 86.15% coverage. The dev data helped choose the checkpoint and many recipes; subdividing it afterward cannot undo that exposure. Three seeds measure optimization stability, not sampling or school generalization. The retired diagnostic also influenced margin/weight selection and must remain retired. Its reported advantage interval must not be reused as a confirmatory comparison.

The weighted BM25/AITeamVN result is a useful precision/coverage warning: 100% selected top-one at only 55.38% transferred coverage does not meet the 70% coverage floor. Temperature fitting increased OOS softmax confidence and was correctly rejected. Neither result justifies production promotion.

The 41-unit/43-label ontology and 13 added labels remain subject-review candidates. The 26-row packet is a small review handoff, not a corpus sufficient for training or acceptance. Teacher approval of a label does not transform a generated row into an authentic observation or grant rights.

## Revised training and competitive evaluation

The companion v2 protocol preserves v1 for historical reproducibility and is explicitly **proposed, not a frozen authorized trial**. Existing admission validates its increased split counts; the new dev subpartition and clustered analyses still require evaluator/custodian implementation before execution.

1. Start with original adult-authored Vietnamese observations and original assessment items; do not depend on textbook scraping or a vendor. Keep fictional learner cases distinct from collected learner records. Secure author permissions for the exact training/evaluation/serving purposes and publish the reviewed ontology. Use the current 26 rows only to rehearse the review process.
2. Target 1,200 train, 600 dev (300 checkpoint/recipe selection, 300 untouched calibration), 900 sealed test (600 in-scope, 300 OOS), and 200 prospective challenge cases. This is a 2,900-case planning target, not a power calculation. Include at least 10 sealed in-scope cases per approved label where feasible; report label incidence for multi-positive cases. Expand weak or underpowered slices rather than hiding them behind the aggregate.
3. Assign connected author/source/scenario/paraphrase families before writing variants. Calibration authors and families must be absent from checkpoint selection as well as training. Hold out an entire school for transfer; a third school is needed before claiming broad public-school generalization. Preserve natural teacher wording, no-diacritic/typo/short notes, plausible misconceptions, ambiguous multi-concept cases, near-domain OOS, admin requests, prompt injection, unsupported curricula and insufficient evidence.
4. Compare BM25, frozen E5, reviewed-prototype E5, equal BM25/E5 RRF, equal BM25/AITeamVN RRF and the margin .20/weight .50 three-seed adaptation. Keep a small fixed trial budget. Choose on selection dev, calibrate once on untouched calibration, freeze all candidates/policies, then evaluate the sealed cohort once. Store a custodian-controlled consumption ledger: the current evaluator prevents overwriting one output path, not a second evaluation under a different path.
5. Add at most one stronger frozen embedding challenger after the clean corpus exists. [BGE-M3's model card](https://huggingface.co/BAAI/bge-m3) describes multilingual dense/sparse/multi-vector retrieval; [Qwen3-Embedding-0.6B's card](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) supplies another candidate. Neither has been run here. Pin revision/license/tokenizer/pooling/instruction recipes and target-device cost; do not load a new architecture through the E5 mean-pooling recipe. [VN-MTEB](https://arxiv.org/abs/2507.21500) provides 41 Vietnamese datasets across six tasks, largely translated; it is a useful external diagnostic, not a replacement for teacher-task evidence.
6. Use paired bootstrap samples of independent author/source clusters, keeping both candidates' predictions together. Report selective-accuracy ratios at frozen, comparable operating coverage, plus coverage differences and uncertainty. Equal realized coverage may not occur under frozen thresholds: the current comparator appropriately refuses mismatches; do not retune on test to manufacture equality. Predeclare a tolerance or a supplementary risk/coverage comparison on dev. A shared-selected-only intersection answers a different question and must not replace the primary population.

## Teacher satisfaction: what to collect and how to decide

The first six consenting adults can run formative fictional-case walkthroughs. That identifies usability issues, not A6 acceptance. Follow with a proposed 24-teacher, three-school counterbalanced study of six paired task types. Treat that size as feasibility planning; estimate teacher-level variance and power before freezing an acceptance trial. Teachers should author/assess cases appropriate to their Physics, Chemistry and Biology expertise.

| Outcome | Required raw fields / denominator | Proposed acceptance rule |
| --- | --- | --- |
| Retrieval correctness | reviewed relevance, emitted set, scope outcome; every in-scope and OOS case | raw top-three ≥90%, selected top-one ≥85%, in-scope coverage ≥70%, OOS false suggestions ≤5%; Wilson intervals and cluster bootstrap reported |
| Competitive advantage | paired candidate/control outputs with frozen policies | ≥5 percentage-point selected top-one gain, paired 95% lower bound >0, at predeclared comparable coverage; strongest eligible control, not only weakest baseline |
| Scientific quality | blinded votes on claims, diagnostic/practice alignment, answer keys, clarification | entailed claims ≥95%, aligned practice ≥90%, correct keys ≥95%, appropriate clarification ≥90%, zero critical errors |
| Teacher efficiency | pseudonymous teacher/task, order, condition, onboarding, active and elapsed time, correction time, failed/abandoned tasks | ≥30% total task-time reduction with teacher-cluster 95% lower bound ≥30%; quality loss no worse than 5 points plus absolute scientific floors |
| Workflow usability | task success without facilitator, hints, edit/reject/accept actions, error category | ≥90% unassisted completion; report correction burden and failures, not acceptance-click rate alone |
| Satisfaction | task-level ease 1–7; session SUS; free-text reason to stop/continue | proposed SUS ≥75 and median ease ≥5/7; supportive metrics only, not evidence of learning |
| Educational benefit | approved pre/post and delayed transfer scores, arm, classroom, missingness | separate A2 cluster-aware trial with frozen meaningful effect and power; a pilot or time-saving result cannot prove learning benefit |
| Integration | source ID/version, mapped destination, approved payload hash, receipt, readback, retry/conflict | 100% exact approved-record reconciliation; no duplicate publication or wrong learner/class |

Use six tasks: import/correct an assessment; inspect source evidence; review a concept suggestion; choose or reject a diagnostic; prepare/check a printable practice sheet and key; revise/export a source-backed comment. Randomize AB/BA order with matched but different cases. Include onboarding amortization transparently and report all assigned tasks, incomplete cases, active time and end-to-end elapsed time. Record teacher override reasons without putting raw student text into telemetry. Satisfaction cannot be ensured before teachers supply these measurements.

## School shortlist and vendor-independent entry

**First approach: Trường THCS và THPT Nguyễn Tất Thành, Hanoi National University of Education, 136 Xuân Thuỷ, Hà Nội.** The university affiliation, lower-secondary provision and practice/research context make it a plausible curriculum/reviewer partner; this fit is our inference, not an agreement. Confirm Grade 8 KHTN staff capacity and current textbook/assessment practice. The school's [official contact page](https://ntthnue.edu.vn/thong-tin-lien-he-4032) lists office 024 6684 9823 and `c23bcnguyentatthanh@hanoiedu.vn`. This is the Hanoi school, not its similarly named Ninh Bình counterpart.

**Second-site candidate: THCS Nguyễn Văn Luông, 240/110 Nguyễn Văn Luông, Phường Bình Phú, HCMC.** Its [official digital-transformation page](https://thcsnguyenvanluong.hcm.edu.vn/chuyen-doi-so/c/103796) lists a 2024 digital-school-record pilot and 2023 K12Online training. These historical activities suggest an integration discussion is plausible; they do not establish its current vendor or API. Office: (028) 37550335; `thcsnguyenvanluong.phuongbinhphu@hcm.edu.vn`. Use it to test transfer beyond one university-linked school, subject to agreement. Add a district public school outside these major-city contexts through the eventual sponsor; there is insufficient evidence to name an available rural partner now.

**Reserve: a Vinschool lower-secondary campus.** Its [program description](https://vinschool.edu.vn/chuong-trinh-giao-duc/chuong-trinh-giao-duc-pho-thong/chuong-trinh-tong-the/) includes AI/digital skills. It may suit a workflow pilot, but its differentiated program means findings should not be assumed representative of ordinary public-school KHTN. No campus or current vendor is confirmed.

Begin with teacher-owned fictional cases in the standalone browser and reviewed CSV/XLSX/print exchange. This removes vendor procurement from curriculum and adult-usability preparation. A3 still needs an actual named destination, approved interface and reconciled readback. [VNPT vnEdu](https://vnpt.vn/doanh-nghiep/san-pham-dich-vu/phan-mem-quan-ly-giao-duc-viet-nam-vnedu/) and [Viettel SMAS](https://solutions.viettel.vn/vi/he-thong-quan-ly-nha-truong-smas) are documented school-management offerings, not verified APIs for this application. Choose whichever the partner actually uses, including another product; keep `vendor-intake.json` pending until facts arrive.

The first school meeting should obtain a sponsor, two independent curriculum reviewers, a test custodian, six adult walkthrough volunteers, blank approved import/export formats, and current grade/textbook/workflow/hardware facts. Before real records, the accountable operator must determine applicable duties: Vietnam's [Law 91/2025/QH15](https://chinhphu.vn/?classid=1&docid=214590&orggroupid=1&pageid=27160) took effect 1 January 2026. This review does not grant legal authorization. Prefer original adult-authored cases to reduce unnecessary learner-data collection; do not assert that public-source availability settles rights.

## Scaling, monitoring and rollback

RRF rank construction changed from repeated linear searches (quadratic) to one sorted pass (O(C log C)). Exact synthetic score parity is verified at 43, 1,000 and 10,000 labels. Five-run local medians at 10,000: reference 1,013.35 ms, optimized 11.34 ms (~89.4×). This is rank fusion only, excluding encoder/HTTP cost. Current 43-label medians are 0.051 and 0.036 ms; encoder and workflow latency dominate.

Keep exact retrieval and cached catalog vectors now. Measure CPU/RAM, token length, cold start, batch sizes 1/8/16, and concurrent requests 1/4/8/16 at 43/430/4,300 labels on the actual teacher device and intended server. Queueing and failures belong in latency, not only completed warm queries. The historical 28.86 ms CPU p95 is sequential local evidence only; it cannot be inverted into a concurrent school capacity claim. Add ANN only after measured exact-search cost justifies it, and require ≥99% top-three agreement against the exact oracle on a held-out query set. Prototype max-pooling also creates a multiple-comparisons effect as counts grow: bound and balance prototypes, then recalibrate.

Proposed operating limits: ranker p95 ≤1,000 ms and p99 <1,500 ms adapter timeout at agreed concurrency; error/timeout fraction <1%; no critical scientific or cross-learner error. Alert after two five-minute windows above latency/error limits and route to manual review. Monitor weekly coverage and OOS changes (≥10-point coverage fall or OOS >5% triggers investigation), by approved curriculum version and school with denominators; sparse slices remain inconclusive. Suspend automation immediately on any critical error, rights revocation or catalog/checkpoint mismatch. Cache keys include model, catalog, policy and scope version and tenant where text-derived state exists; avoid shared raw-text caching.

Freeze checkpoint, tokenizer, train/calibration manifests, content/prototype rights/reviews, policy, code and runtime hashes. Shadow first; expand only after teacher quality and workload gates pass. Rollback selects the last independently approved artifact, otherwise manual drafting with no ML suggestion; never promote the current unapproved frozen baseline as a fallback. The production promotion registry and fail-closed verifier are now implemented, but no accepted dossier exists, so deployment remains blocked.

## Remaining blockers and ownership

| Blocker | Resolution prepared here | Who must supply remaining evidence |
| --- | --- | --- |
| No school/vendor | named shortlist, official contacts, standalone/file-first sequence | school sponsor confirms participation; admin supplies current vendor and supported interface |
| No authorized reviewed corpus | original-authorship strategy, v2 split targets, existing intake/review/admission tools | authors, rights owner, curriculum reviewers |
| Biased diagnostics / no sealed custody | independent calibration and held-out-school plan; explicit evaluator gaps | evaluation engineer plus independent custodian implement handoff/ledger/cluster analysis and execute frozen study |
| Calibration/scaling defects | code changes, fail-first regressions, fresh benchmark | engineering retains regression routing |
| Teacher satisfaction and learning unknown | concrete task/quality/time/satisfaction measurement plan | consenting teachers and independent evaluator supply actual outcomes |
| Target deployment/hardware unknown | capacity matrix, limits, fallback and monitoring rules | operator/security owner validates intended environment |

These are unresolved external dependencies or explicit next engineering gates, not evidence that teacher use has been satisfied. The original readiness artifact remains unchanged and NO-GO.

### Follow-up implementation

The [production-readiness follow-up](production-ml-readiness-20260906.md) implements the partition handoff and atomic local consumption ledger described above, trains three additional candidates and reports broader negative diagnostic results. Restricted operational custody and independent field acceptance remain outstanding. Consult that follow-up for current evaluator behavior rather than the earlier gap description.
