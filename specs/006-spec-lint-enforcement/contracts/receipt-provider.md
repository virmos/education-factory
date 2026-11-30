# Trusted read-only receipt provider

Status: proposed provider-neutral contract. OP-01 must be resolved before real admission is enabled. Existing optional supervisor libraries are references, not an approved trust anchor.

## Interface boundary

```python
# Proposed interface, not an importable API today.
class ReceiptProvider(Protocol):
    def resolve(self, reference: ReceiptReference,
                expected: ExpectedRunContext,
                deadline: MonotonicDeadline) -> VerifiedReceipt: ...
```

ExpectedRunContext is built by the validator from protected current policy, source inventory, registry/subject, actor authorization, requested environment and controller acceptance window. It is not copied from receipt fields. Include expected project/subject/run/attempt, manifest and evaluator/fixture/runtime identities, required observation sets and trust policy version.

The provider returns immutable raw receipt digest, authenticated issuer identity, controller terminal state, scope, window, complete results, same-surface artifacts and their digests, cleanup and review/challenge references. It may return a typed error; it cannot promote a pack or modify product data.

## Trust and validation order

1. Resolve provider configuration from a protected trusted source. Subject content cannot set executable, public key path, root directory or network endpoint.
2. Obtain raw receipt/controller state through the approved read-only interface. Refuse unknown provider/run/attempt, unavailable artifacts and unsupported versions.
3. Authenticate issuer through independently pinned key/provider identity. A signature verified against a key supplied in the receipt is not trusted provenance. Refuse revoked keys and fixture/legacy diagnostic issuers.
4. Validate typed receipt schema before using booleans/counts/timestamps. Reject strings such as `"false"`, nulls and bool-as-int counts. If transport authenticity exists, still validate payload semantics.
5. Compare project/subject/environment/run/attempt and acceptance window to expected context. Do not stitch a retry's results into a previous attempt.
6. Compare current input/semantic/schema/config/evaluator/fixture/runtime digests, including scope-bearing manifest and registry fields. Named product admission requires admitted/deployed identity agreement supplied by its trusted runtime evidence.
7. Require all positive predicates below; publish exact rejecting reason if any fails.

```text
authenticated issuer AND authorized subject/context AND current window
AND terminal completed AND product verdict pass AND closure eligible true
AND expected obligation/scenario/assertion sets = collected = completed
    = evidenced = receipted sets
AND all required observations pass AND no skipped/blocked/unknown child
AND exact same-surface artifacts verified AND cleanup complete
AND independent current semantic/adversarial challenge valid
AND current source/policy/evaluator/runtime identity matches
```

For a nonempty required admission scope, scenario/assertion sets cannot be empty. Count equality is only a consistency check after ID reconciliation. Unexpected IDs are errors, not evidence for expected IDs. N/A excludes a requirement only via an independently reviewed current applicability record.

## Time contract

Aware UTC timestamps, monotonic elapsed deadline. Require `startedAt <= completedAt < expiresAt` and `now < expiresAt`; exact expiry is invalid. CompletedAt may exceed trusted now only within a protected provider skew bound; missing bound or acceptance-window policy is incomplete. Source revision mismatch invalidates regardless of age. No arbitrary fixed freshness TTL is asserted here. Test clocks cannot be selected by untrusted production CLI input.

## Errors

| Error | Exit | Recovery |
|---|---:|---|
| No configured read-only provider/trust root/window | 2 | Platform supplies OP-01 and verifies actual interface. |
| Timeout / process crash / unavailable required evidence | 2 | Record terminal dependency blocker; rerun with same expected scope after repair. |
| Malformed present evidence / invalid signature / foreign issuer or scope | 1 | Obtain correct authenticated run, no local JSON repair of authority. |
| Failing/nonterminal/skipped/empty execution | 1 | Execute missing required work; new completed attempt. |
| Expired/revoked/drifted receipt | 1 | Revalidate trust or rerun under current inputs/window. |
| Input changed during verification | 2 | Restart from current immutable snapshot. |

## Fixture and integration boundary

Internal unit tests may inject a deterministic provider to test all rejection predicates. Such objects never enter production trust resolution. If a public diagnostic import mode exists, it marks `evidenceMode: fixture` and `admission_eligible: false`. A signed test receipt does not become trusted merely because it is syntactically valid.

Integration verifies actual provider identity, controller state, reference resolution and artifact digests on a harmless authorized run. Product acceptance still needs its own mapped live consumer evidence. Do not call `admit_feature_pack` or another mutating promotion helper from lint.

## Existing optional implementation references

`/home/ubuntu/.config/reasonix/supervisor/core/receipts.py` provides `strict_verify_receipt` and `resolve_closure`; `feature_admission.py` performs additional mutable admission checks. An adapter may reuse validation primitives behind pinned issuer/context verification after compatibility review. The local `reasonix` coding-agent binary lacks the documented status command, so no assumed controller shell command is prescribed.
