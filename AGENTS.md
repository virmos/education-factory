# Agent Instructions

## Read taste first (mandatory)

Before answering a question, explaining a design, reviewing code, or writing code in this repository:

1. Read `.commandcode/taste/taste.md`.
2. Read every category file it references, for example `.commandcode/taste/<category>/taste.md`.
3. Apply those preferences to both content and presentation before producing the substantive answer.

Do not answer first and check taste afterward. If a referenced taste file is missing or unreadable, say so explicitly instead of proceeding silently.

## Explanation style

- Lead with the plain-language story. Put identifiers, codes, and file paths after the reader understands what the thing does.
- Gloss every domain identifier or internal code in plain language on first use.
- Walk a mechanism end to end on one concrete example with real values, showing where each input comes from and what it operates over. Do not restate a formula or paraphrase code as the explanation.
- Separate measured numbers from inferred or illustrative numbers, and state the basis of any comparison explicitly.
- End with one decisive bottom line, not a menu of speculative options.

## Evidence discipline

- Back factual claims with traceable evidence: a file and line, a page and quote, or a recorded artifact.
- Do not present a design document's own claim as proof that the behavior exists.
- For capacity or performance numbers, derive them from the code and recorded benchmarks rather than generic assumptions.

## Rule to enforcer

Every rule below names what actually fails when it is broken. A rule whose enforcer reads "prose only" is a known gap, not an exemption. When a mistake repeats, move the rule one level up this table (see `.agents/skills/correct/SKILL.md`) and delete the prose.

| Rule | Enforced by |
|---|---|
| No comments unless asked | `SLOP-007` in `tests/architecture/test_invariants.py` (rationalisation markers only); otherwise prose |
| No unjustified suppressions (`# noqa: S608`, `# type: ignore`, `//nolint`) | `SLOP-003` in `tests/architecture/test_invariants.py` |
| No silent `except: return None` | `SLOP-002b` in `tests/architecture/test_invariants.py` |
| Domain must not import the API layer | `ARCH-001..007` in `tests/architecture/test_invariants.py` |
| HTTP egress confined to known modules | `ARCH-008` |
| No DB or HTTP in `ml/`, `ai/` | `ARCH-009` |
| Scoring temperature pinned to 0.0 | `temperature` tests in `tests/architecture/test_invariants.py` |
| No unsafe model deserialization | `ML-001` |
| Every page renders a title and heading | `tests/e2e/test_browser_journeys.py` |
| Migrations already on `main` are immutable | `SQL-002` in `tests/integration/test_schema_governance.py` (base-ref git blob) |
| Tenant tables lead with `tenant_id`, RLS forced | `SQL-003`, `SQL-004` |
| `SECURITY DEFINER` pins `search_path` | `SQL-005` |
| Python and Go must pass native linters + tests | `factory-gate.sh check` and `verify` |
| A Go test file cannot be deleted to pass | static `func TestX` floor in `tools/factory_gate.py` |
| Deleting tests requires human approval | `test_count_decreased` gate in `factory-gate.sh land` |
| Governance and build files need human approval | `GOV-001` and `go.mod`/`Makefile` basenames |
| A receipt must match the verified commit and base | `RECEIPT_STALE`, `RECEIPT_BASE_DIVERGED`, `RECEIPT_ADAPTER_MISMATCH` |
| Cleanup runs before verification | routine: `deslop`, `no-comments`, `unslop` skills (agentic); the SLOP rules cover the mechanical half |
| Design before a boundary-crossing change | routine: `architect` and `arena` skills |
