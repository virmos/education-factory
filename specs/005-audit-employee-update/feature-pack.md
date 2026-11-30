# Audit employee feature pack

Status: draft / knowledge-incomplete, reviewed 2026-09-07. Retain 12 consumers,
8 journeys, 17 scenarios; strengthen them with 54 assertion obligations.
Counts describe authored contracts, not executed coverage.

The outcome is independent Audit editing/creation with correct Audit readback
and unchanged HRE data and operational side effects. Read acceptance-contract.md
for the fixture, invariants, failure states, consumer matrix and runtime
strategy; contracts/interfaces.md for actual transports; enforcement-ledger.json
for exact oracle identities.

All twelve consumers bind to existing journeys. Independent downstream
readers and legacy/config/tabular writers need separate results within the
export journey. Both bulk create/update need separate worker results within
the bulk journey. V1/v2 and bypass variants are explicit obligations.

No additional top-level journey is justified. Reuse run-owned setup and observe
quarantine during existing mutations. Put field, scope, validation and race
permutations at the cheapest effective layer; retain real browser actions and
each worker/artifact boundary.

Responsibility roles are assigned in implementation-contract.md. D01–D10 are answered; the revised D01 supersedes the earlier collision proposal. Every evaluator/rejection pointer currently
absent is marked written-only. Schema validity cannot resolve policy or prove
enforcement. Canonical source belongs to the registered Reasonix workspace;
pack-proposal is the revised repository candidate. Public synchronization was attempted but blocked; it is not currently identical to canonical source. Public edits invalidate previous
semantic review/plan/receipt; no scenario is approved or activated here.
