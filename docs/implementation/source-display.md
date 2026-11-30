# Bài làm nguồn: nội dung dễ đọc, bản gốc giữ nguyên

The evidence API adds nullable `result_payload` to current/history detail rows,
inbox rows and timeline rows. It is the exact immutable result payload linked
by `result_revisions.evidence_revision_id` to that evidence revision, not a
reconstruction from the prose `text`. Free-text observations have null payload.
Existing fields and authorization stay unchanged. The browser displays question
and outcome labels from the content catalog and the original answer/unit.

One tenant-scoped batch read attaches payloads to each page. Migration 014 adds a
B-tree index on `(tenant_id, evidence_revision_id)` for these lookups. Page bounds
remain unchanged. This is not a measured speedup claim. Backend and frontend may
be rolled out separately: an older response without the additive field falls
back to the existing source text. History uses its own revision payload, never
the current answer. Unknown catalog mappings use neutral labels.

The synthetic fixture placeholder `Synthetic teacher-reviewed response` is
presented as “Tệp minh họa chưa có câu trả lời gốc.” only in synthetic sessions.
No answer is invented. Real-session text and imported raw payloads remain intact.
Displayed strings are HTML-escaped by the existing consumer. The field contains
already-authorized result information and does not grant access to another
student, class or tenant.

E01 tests verify current/history/list/timeline agreement after correction, raw
history retention and cross-tenant denial. E08 tests free-text preservation and
browser source/history labels before and after a real correction, with a second
student as control. E11 covers migration/recovery routes. The regression asserts
wrong visible enums fail, rather than only checking the correction form labels.
