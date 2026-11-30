# Fixed-candidate transfer check — 6 September 2026

Run: `codex-demo-gauntlet-20260906-25-transfer`. The loop24 candidate learns its training rows, but still emits unrelated concepts on the existing development probe. It is **not installed as the default teacher model**.

The recipe, weights and 0.5 serving threshold were frozen before this run. We compared only the original seed17 checkpoint with loop24's last-epoch seed17. The 20 cases in `demo/model-diagnostics/teacher-v1.json` are AI-authored and previously exposed in development, not a blind test or independently reviewed teacher acceptance set. No fitting, threshold search or checkpoint selection occurred.

| Actual serving behavior | Original | Candidate |
|---|---:|---:|
| Correct first concept, 16 positive cases | 2 | 11 |
| Correct concept among first three | 8 | 13 |
| Correct concept actually emitted at threshold | 0 | 12 |
| Positive cases with any other concept emitted | 0 | 10 |
| Positive cases with no suggestion | 16 | 0 |
| Suggestions on 4 no-match cases | 0 | 1 |

These counts overlap: a case can contain both the correct suggestion and an incorrect extra suggestion. Zero wrong suggestions from the original is accompanied by complete abstention. Raw sigmoid outputs are not calibrated confidence percentages. The comparison uses the real `ml.serve.app_for` endpoint in FastAPI's in-process client and the real teacher adapter through an HTTP mock transport; it is not a network latency benchmark. Full requests, outputs, checkpoint hashes and fixture hash are retained in `transfer.json`.

Specific failures make the next work concrete. The candidate adds calculation/chemistry to a fractions observation, confuses several accentless observations, and suggests presentation steps for “Chưa có bài làm để biết học sinh thực hiện nội dung nào.” That last sentence supplies no observed work; suggesting a learning topic is inappropriate. Simply raising a threshold on these exposed examples would not demonstrate generalization.

The candidate also ran in an owned loopback inference process through the real teacher browser. The example about converting 250 cm³ to litres produces “Đổi đơn vị thể tích”. Clicking it clears stale assessment-task context and does not confirm a teacher judgment. Killing the model process removes suggestions and exposes manual selection; restarting recovers the same pinned checkpoint. Screenshots, fetch response bodies, console and page-error observations are in `browser-retry/teacher-ai.json` and adjacent images.

The browser rehearsal now supports an explicit experimental `--checkpoint` and always uses a freshly seeded disposable database. It verifies checkpoint integrity and binds the app's version/hash/catalog to that checkpoint without editing the main deployment file. The initial attempt revealed that database settings must retain `SecretStr`; that harness error was corrected before the successful retry. The main database and its existing observations remain untouched by these runs.

Next: expand the abstention and accentless-language regression fixtures, identify whether score calibration and training data coverage can address the errors, then evaluate on separately prepared cases. Keep teacher confirmation mandatory. Neither this development probe nor browser correctness establishes classroom effectiveness.
