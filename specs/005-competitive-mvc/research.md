# Research decisions and resolved assumptions

## Decision: preserve existing architecture and add missing handoffs

Rationale: current source already has reusable library extraction, assessment/lesson services, outbox workers, revisioned teacher evidence and local isolation. The expensive gaps are integration and qualification, not absence of a framework. Alternatives: rewrite as microservices or merge both question stores. Rejected because they increase migration risk and obscure existing verified controls. Use explicit source-to-assessment bridge and immutable revision identities.

## Decision: expand parity scope to current competitor capabilities

The agent's [competitor research](competitor-research.md) inspected official descriptions. CP01–CP16 are must-plan overlap capabilities, including paper grading, reusable libraries, exam matrices, native LMS grading and bulk feedback. No hands-on competitor tests were performed. CP17 remains a proposed differentiator; absence of competitor documentation does not establish exclusivity. Sources, product plans, access date and limitations are retained in that research file.

## Decision: AI verification replaces work, not observations or authority

[AI verification](ai-verification.md) gives executable preparation for every A1–A6 gate. AI agents author original synthetic fixtures, operate actual applications/workers, review pedagogy for plausibility, challenge output, prepare licenses/studies and test acceptance denial. AI_ENGINEERING_READY can proceed without external people. MVC_ACCEPTED still requires actual external inputs under existing contracts. Alternative: rename synthetic results as human verification. Rejected because it would misstate observations and corrupt the system's own admission invariants.

## Decision: no human worker dependency

`scripts/rehearse_library_browser.py` already launches real library worker subprocesses. Extend that pattern to scoring, projection, export, connector and paper workloads in disposable runtimes. An agent operates the process and collects receipts. A narrated worker or prewritten successful row is not runtime evidence.

## Decision: fix fresh evaluator escapes before new claims

The current [September 13 review](../../evidence/codex-readiness-review-20260913/review.md) reproduced one-attempt/NaN performance eligibility and INVALID comparison status eligibility. CM02/CM03 explicitly schedule fail-first negatives and nearest valid controls before implementation. Old 62/35 successful test reports remain historical. Changing source invalidates their qualification scope; no scoring corpus is relabeled or retrained during planning.

## Decision: explicit external access and hardware dependencies

No school/vendor/paid model account was supplied. Local emulators, original fixtures and available local weights allow engineering tasks. A named deployment, genuine permissions and real competitor access remain separate execution inputs. No blocking clarification is needed to specify the local system. If a planned provider or OCR library is selected during implementation, verify current official documentation, license, dependency compatibility and resource use before installation; this plan does not pretend that choice has been benchmarked.

## Decision: canonical benchmark policy

The main plan's 360 cases supersede the research's smaller formative starting suggestion. Eight bundles are reporting groups, not an alternate case count. Exact endpoint/margin definitions in contracts/interfaces.md govern confirmation: completion, error noninferiority, cost parity and optional superiority are different measurements. Prospective sample expansion is permitted based on pilot variance; post-result threshold relaxation is not. Both low-power comparisons and inaccessible competitors remain unqualified.

## Decision: manual Spec Kit compatibility

The repository has constitution/templates but no `.specify/scripts/bash/check-prerequisites.sh`, `setup-plan.sh`, `update-agent-context.sh` or extensions.yml. Use checked-in templates directly, create the new feature directory, validate its actual artifact graph and manually update feature/context pointers. No unavailable helper is reported as executed. Existing feature004 remains an implementation dependency and is preserved.
