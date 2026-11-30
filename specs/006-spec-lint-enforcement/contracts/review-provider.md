# Trusted independent review provider

Status: proposed read-only interface; OP-06 is owned by documentation governance and verification platform. This interface is distinct from the runtime receipt provider.

```python
# Design contract; not implemented today.
class ReviewProvider(Protocol):
    def resolve(self, review_ref: ReviewReference,
                expected: ExpectedReviewContext,
                deadline: MonotonicDeadline) -> VerifiedReview: ...
```

ExpectedReviewContext comes from protected current source, policy, graph, subject and actor data. It includes required review kind (`source-scope-oracle` at ready, plus `semantic-adversarial` at admission), author principal, source/graph/policy digests and required finding dispositions. Candidate content cannot supply authority by declaring a reviewer name.

Provider must expose an authenticated immutable review revision, reviewer principal and role authorization from an independent authority, reviewed digests, approval/finding state, effective/expiry bounds and current revocation state. A source-control review API or a controlled review service may implement it; no specific remote service is assumed available. Select and verify actual transport in OP-06, then pin provider registration outside candidate content.

Require reviewer principal distinct from author, authorized role for this subject/domain, current source/graph/policy revision, no unresolved material findings, unexpired approval and no revoked authority. A later edit or dismissal invalidates the affected transition even when the review ID remains unchanged. Typed finding severity/disposition must be checked; prose claiming “approved” cannot override open material findings.

Missing provider/authorization lookup or timeout returns exit 2; present but self-authored/stale/revoked/unauthorized review returns exit 1. Both refuse ready/admission. A valid same-stage control requires current independently authenticated review; fixture identities can exercise unit logic but cannot produce real workflow acceptance.

Independent agents may produce proposed review findings during authoring. Their output is not automatically a trusted VerifiedReview: the owning workflow must establish identity, authorization, reviewed revision and decision provenance. Do not substitute a model score for semantic judgment or authentication.
