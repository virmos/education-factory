# Public curriculum research and experimental training — 6 September 2026

The user authorized research on public school/curriculum information and continued local training. This enables a local experiment; it does not establish school agreement, actual teacher review or ownership of textbook prose. No school was contacted and no student roster, image, quotation, assessment record or other identifying data was collected into the corpus.

## What the public sources establish

| Source | Verified finding | Limit |
| --- | --- | --- |
| [Government textbook announcement](https://baochinhphu.vn/ket-noi-tri-thuc-voi-cuoc-song-la-sach-giao-khoa-thong-nhat-toan-quoc-tu-nam-hoc-20262027-10225122622052997.htm), 26 December 2025 | Reports Decision 3588/QĐ-BGDĐT choosing *Kết nối tri thức với cuộc sống* nationwide from 2026–2027 | National policy does not establish a particular class's weekly sequence or teacher practice |
| [THCS Nguyễn Văn Luông homepage](https://thcsnguyenvanluong.hcm.edu.vn/) | Lists Grade 8 KHTN teacher guide for *Kết nối tri thức*, dated 19 September 2023 | Historical resource listing; guide URL later returned 403 and its full text was not acquired |
| [NXB Giáo dục Grade 8 portal](https://taphuan.nxbgd.vn/lop-8) | Lists Grade 8 science and the wider subject curriculum | Portal indexing is not a blanket training license; lesson text was not copied |
| [HNUE Nguyễn Tất Thành classroom report](https://ntthnue.edu.vn/ung-dung-ai-trong-mon-vat-song-khi-lop-hoc-tro-nen-thong-minh-hon-5006), 12 April 2026 | Describes Grade 6A1 biodiversity work, peer review and human critique of AI feedback | Grade 6 workflow evidence, not Grade 8 effectiveness or acceptance evidence |
| [HNUE activity index](https://ntthnue.edu.vn/hd-hoc-sinh/?page=6) | References Grade 8 interdisciplinary activities | Exact 2026–2027 Grade 8 KHTN textbook adoption and class-level timetable were not verified |

The scoped science domains are chemistry (changes, reactions, quantities and common compounds); physics (density, pressure, buoyancy, moments, electricity and heat); human biology; and ecology/environment. The current repository maps these to 41 units and 43 draft labels. Public curriculum context supports this domain focus, but does not independently validate the ontology or proposed labels.

The HNUE classroom workflow suggests a useful teacher requirement: AI feedback must remain reviewable against explicit criteria and teachers/students must be able to disagree with it. No student quotations or school lesson text entered training. No vendor is required for this local experiment.

## Training actually performed

Created 102 original AI-authored fictional science/OOS observations; the existing sensitive-content validator rejected one adversarial personality-label example. The original file and rejection remain preserved. The accepted 101 records comprise **86 in-scope examples (two per label) and 15 OOS examples**. All are `generated=true`, `data_origin=synthetic`, `split=train`, with zero teacher reviews and one honest shared generator/source family. No split-dependent author renaming was used.

The examples are original descriptions of basic scientific facts, misconceptions and situations. Public pages were used only for scope and bibliographic research, not copied into the corpus. Existing draft label descriptions remain unreviewed. This is a diagnostic corpus, not school-authored training evidence.

A fixed two-epoch run adapts the last two layers of the existing frozen multilingual E5-small encoder, seed 43, batch size 4, hard-negative margin 0.20 and weight 0.50. It starts from the frozen base rather than inheriting the prior source-derived adapter. No dev observations entered training or checkpoint selection; the final epoch was predeclared. This deliberately small run is not a replacement for the 2,900-case reviewed-data plan.

The initial input failure and a CUDA deterministic-configuration failure are preserved. The successful retry set `CUBLAS_WORKSPACE_CONFIG=:4096:8`; deterministic algorithms remain enabled. The new checkpoint is under `.local/models/public-curriculum-original-e5-20260906-retry/seed-43`, marked `EXPERIMENTAL_NOT_PROMOTED`. No production configuration or previous model was replaced.

## Evaluation interpretation

The evaluation uses the existing 206-row generated development diagnostic, with BM25, frozen E5, the new adapter, equal-weight fusion controls and the historical generated-data adapter. It measures raw ranking without fitting a new confidence threshold. The historical adapter previously selected on that dev set and is an optimistic reference. No result here is an independent school-held-out or teacher-satisfaction result. The script verifies a fresh score probe after checkpoint reload and binds data/model hashes.

Exact results are in `evidence/codex-public-curriculum-training-20260906/evaluation-summary.json`; detailed predictions, denominators, intervals and per-row outcomes are in `evaluation.json`. Training-only data validation and the routed E14 checks are recorded separately. Repeated seeds or a higher generated-data score would not replace independent teacher review.

Public research removes the need to wait for a school/vendor to start bounded original-data experiments. School acceptance, reviewed labels, independent calibration/test custody, target-device concurrency and actual teacher quality/time measurements remain separate gates. The previous v2 readiness and reviewed-corpus protocol remain in force for promotion.

## Observed result

On 156 in-scope rows within the 206-row generated diagnostic, frozen E5 scored 112/156 (71.79%) top-one and 144/156 (92.31%) top-three; the new adapter scored 135/156 (86.54%) and 156/156 (100%). The top-one difference is +14.74 percentage points. BM25 scored 66.67% top-one; equal BM25/new-adapter RRF scored 74.36%, so fusion is not selected. The historical adapter scores 100% on data that previously influenced its selection and is not an independent competitive target. All three encoders reproduce their score probe within 1e-5 after reload. E14 executed 108 passing tests but remains blocked for external evidence. No OOS rejection claim follows from forced-emission ranking.
