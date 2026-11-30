# 02. Student Assessment Runtime & Client UX

## 1. Scope and operating assumptions

The runtime is the only component that faces students directly, on devices the platform
does not control, over networks it cannot assume. Its governing assumptions are:

| Assumption | Consequence |
|---|---|
| Connectivity is intermittent and asymmetric | Writes must succeed locally first; the server is a replication target, not a synchronous dependency |
| Devices are low-cost, shared, and may be closed abruptly | Durable local storage and crash recovery are mandatory |
| Test anxiety distorts behavior | The UI must communicate sync state honestly and never punish a network event |
| The client is hostile | All client-supplied values, including timestamps and submission payloads, are untrusted (`00 §2`) |
| Student text is attacker-controlled | Rendering and scoring treat it as data, never as markup or instructions (`02 §8`, `03 §4`) |

### 1.1 Non-goals

- No webcam, microphone, geolocation, or full-device surveillance. Integrity telemetry is
  event-based and disclosed (`02 §5`).
- No client-side authoritative timing. The server owns the clock (`02 §6.1`).
- No client-side scoring. The client holds no answer keys for objective items.

---

## 2. Client architecture

```mermaid
flowchart TB
    subgraph Shell["App shell (cached by service worker)"]
        UI["Views: nav, question, keyboard, status"]
        SW["Service worker: asset cache, sync replay trigger"]
    end
    subgraph State["Answer state"]
        MEM["In-memory store (single source for render)"]
        LS["LocalStorage: hot snapshot per attempt"]
        IDB["IndexedDB: durable outbox + snapshots"]
        LOCK["Web Locks / BroadcastChannel: single writer"]
    end
    subgraph Net["Network layer"]
        SYNC["Sync engine: debounce, backoff, merge"]
    end
    API["API server"]
    MEM <--> LS
    MEM <--> IDB
    UI <--> MEM
    MEM --> SYNC --> API
    SW --> SYNC
    LOCK --> SYNC
```

**Storage roles:**

| Tier | Data | Lifetime | Why |
|---|---|---|---|
| Memory | Live answer state | Tab session | Fast render |
| LocalStorage | Snapshot of current attempt | Until submit / 7 days | Cheap synchronous read on reload |
| IndexedDB | Outbox of unsent mutations + full snapshots | Until acknowledged + 30 days | Durable across crashes; async, larger quota |
| Service worker cache | Static assets | Versioned | Offline app shell |

LocalStorage is used only for small, hot data (a single attempt snapshot). IndexedDB holds
the outbox because it is transactional and can be written without blocking the UI thread.

---

## 3. Offline-first write protocol

### 3.1 Local state model

For an attempt, the client maintains a map from `assessment_item_id` to an answer record:

$$A = \{ \text{item\_id} \mapsto (\text{value}, \text{seq}, \text{device}, \text{state}) \}$$

- `seq` is a per-device monotonically increasing counter (Lamport-style).
- `device` is a stable per-installation UUID.
- `state` cycles through `CLEAN → DIRTY → SYNCING → CLEAN`, or `→ ERROR` on failure.

### 3.2 Write path

On every mutation:

1. Update the in-memory record; set `seq = seq + 1`; set `state = DIRTY`.
2. Write a snapshot to LocalStorage synchronously (cheap, survives immediate crash).
3. Schedule an outbox append to IndexedDB (async, durable).
4. Reset the debounce timer for that item (default 1.5 s) and the global sync timer
   (default 15 s).

The debounce is **per item plus global**: typing in one field does not delay syncing of a
different field that stopped changing earlier.

### 3.3 Conflict resolution

Concurrency cases are rare (a single student editing a single answer) but must be
*defined*, not discovered:

- The server stores `(draft_version, payload)` per attempt and per-item `(seq, device)`.
- On `PUT /draft`, the client sends its full per-item vector.
- The server merges **per item** by choosing the record that is greater under the total
  order
  $$(seq_a, device_a) \succ (seq_b, device_b) \iff seq_a > seq_b \ \vee\ (seq_a = seq_b \wedge device_a >_{\text{lex}} device_b)$$
- The server responds with the merged version and the merged payload for any items where
  the server's record won. The client applies the server's winners and marks them clean.

This is last-write-wins with a deterministic tie-break. A CRDT is intentionally rejected
(ADR-5): there is no genuine concurrent-edit semantics to preserve for a single answer
field, and CRDTs would add merge complexity and payload size without benefit.

**Version fencing:** the server rejects an update whose `base_version` is older than the
stored version *and* whose items are all dominated, returning `409 DRAFT_STALE` plus the
current server state so the client can reconcile rather than overwrite.

### 3.4 Retry and backoff

Failed syncs are retried with exponential backoff and full jitter to avoid synchronized
retry storms after a network returns:

$$t_n = \text{rand}\!\left(0,\ \min(t_{\max},\ t_0 \cdot 2^{\,n})\right), \quad t_0 = 1\ \text{s},\ t_{\max} = 60\ \text{s}$$

After $n_{\max} = 12$ consecutive failures the client surfaces a persistent offline badge
and continues to accept input.

### 3.5 Multi-tab and multi-device coordination

- A **Web Lock** (`navigator.locks`) named `attempt:{id}:sync` ensures only one tab
  performs network sync; other tabs listen on a `BroadcastChannel` and apply updates.
- If a second tab opens the same attempt, it becomes read-only for that attempt and shows
  "editing in another tab," preventing divergent local states.
- Multi-device concurrency is not supported for in-progress attempts; a second device sees
  the server state and must take over explicitly, which finalizes the first device's
  session.

### 3.6 Draft payload schema

```json
{
  "attempt_id": "8f3b2024-e211-4f12-9c1a-7b3d2ef1904a",
  "base_version": 14,
  "device": "5c9e7a10-2b44-4f0e-9a31-77f1c2aa90b3",
  "items": [
    {
      "assessment_item_id": "3a7c81d0-4822-49aa-bf93-9c2830f6a1e5",
      "seq": 9,
      "raw_text": "n(CaCO3) = 10 / 100 = 0.1 mol",
      "parsed_formula_latex": "n_{\\text{CaCO}_3} = \\frac{10}{100} = 0.1\\text{ mol}",
      "selected_option_ids": null,
      "attachments": []
    }
  ]
}
```

Payloads are capped at 64 KB per item and 1 MB per request; attachments are presigned-
uploaded separately and referenced by ID (`02 §8`).

### 3.7 Quota, eviction, and durability

- The client requests persistent storage (`navigator.storage.persist()`). If denied, it
  warns once and reduces snapshot frequency.
- Outbox entries are evicted only after server acknowledgement or after 30 days.
- If `navigator.storage.estimate()` shows usage above 80% of quota, the client drops
  superseded snapshots (keeping the newest per attempt) before touching outbox entries.
- Snapshots older than 7 days with no activity are pruned; an attempt that old is almost
  certainly submitted or abandoned, and the server is the source of truth.

### 3.8 Crash recovery

On load, the client:

1. Reads the LocalStorage snapshot and renders immediately.
2. Loads the IndexedDB outbox; if non-empty, resumes replay.
3. Calls `GET /attempts/{id}` and merges; if the attempt is already `SUBMITTED`/`SCORED`,
   it routes to the report instead of the editor.
4. Shows an explicit notice when it restored locally: "Restored unsaved answers from
   {local timestamp}."

---

## 4. Formula and scientific symbol input

### 4.1 Design

Students must not need to know LaTeX. Input is driven by a visual palette and an
interactive math field (MathQuill/Mathfield) that maintains an AST rather than a string.

```
[indexed palette click] or [typed shorthand "/"]
        │
        ▼
[MathQuill AST] ──► [synchronous KaTeX preview]
        │
        ▼
[serialize] ──► [clean LaTeX] + [plain-text fallback]
```

### 4.2 Serialization contract

- The field serializes to LaTeX with a **canonical** spacing and macro set, so two
  visually identical expressions produce byte-identical LaTeX. This makes drafts
  diffable and cacheable.
- A plain-text rendering is also exported for accessibility, full-text search, and
  fallback scoring when symbolic parsing is unavailable (`03 §2.2`).
- The palette covers three domains: arithmetic/algebra, chemical notation (subscripts,
  state symbols, reaction arrows), and physical quantities/units.

### 4.3 Accessibility of math

Every rendered formula exposes an `aria-label` with a spoken form (e.g. "n of C a C O 3
equals 10 over 100"), and the math field is operable without a pointer. This is a hard
requirement under `02 §7`.

---

## 5. Integrity telemetry (non-invasive)

Integrity signals are **events**, aggregate, and disclosed to the student before the exam.
The system does not record keystrokes, screens, cameras, or audio.

| Event | Trigger | Severity | Action |
|---|---|---|---|
| `TAB_BLUR` | `visibilitychange` → hidden, or `blur` | Low | Record duration; warn after 3 occurrences |
| `FULLSCREEN_EXIT` | exit from fullscreen | Low | Prompt to return; log |
| `PASTE` | paste in an answer field | Medium | Log character count only; flag if $>150$ chars in one event |
| `TIME_TAMPER` | client−server skew exceeds 5 s (`02 §6.1`) | High | Re-sync and ignore client time |
| `FOCUS_LOST_REPEAT` | $k$ blur events within $T$ | Medium | Bundle into one teacher-visible flag |

**Privacy bounds:**

- Events store no content, only type, timestamp, and a bounded scalar (duration or length).
- Telemetry is visible to the student in a small "integrity log" affordance, preserving
  trust and satisfying transparency expectations (`08 §9`).
- Proctoring flags MUST NOT be used as automatic scoring inputs; they are context for a
  human (`08 §6.1`).

---

## 6. Session lifecycle and authoritative time

### 6.1 State machine

```mermaid
stateDiagram-v2
    [*] --> NOT_STARTED
    NOT_STARTED --> IN_PROGRESS: start (server creates attempt)
    IN_PROGRESS --> SUBMITTING: student submits or timer expires
    IN_PROGRESS --> EXPIRED: expires_at passed + grace elapsed
    SUBMITTING --> SUBMITTED: server commits (idempotent)
    EXPIRED --> SUBMITTING: auto-submit with last draft
    SUBMITTED --> SCORING: worker claims
    SCORING --> SCORED: all items evaluated
    SCORING --> PARTIALLY_SCORED: objective done, semantic queued
    PARTIALLY_SCORED --> SCORED: semantic drains
    SCORED --> [*]
```

Transitions are enforced server-side with row locks; the client state machine is a mirror
that reconciles against the server on every reconnect (`06 §12`).

### 6.2 Server-authoritative timer

At start, the server persists

$$\text{started\_at}=T_0, \qquad \text{expires\_at}=T_0+D+G$$

where $D$ is the duration and $G = 60$ s is the network grace window. It returns
`expires_at`, `server_time = T_1`, and a signed `timer_nonce`.

The client estimates its offset to the server using a round-trip exchange:

$$t_0 \xrightarrow{\text{req}} t_1 \xrightarrow{\text{resp}} t_2$$

$$\widehat{\text{offset}} = \frac{(t_1 - t_0) + (t_2 - t_3)}{2}, \qquad \text{rtt} = (t_3 - t_0) - (t_2 - t_1)$$

and displays

$$\text{remaining} = \text{expires\_at} - (\text{now}_{\text{client}} + \widehat{\text{offset}})$$

Offset is re-estimated every 60 s and whenever an API call returns `server_time`.
Client time is never persisted as authoritative.

**Skew handling:** if $|\widehat{\text{offset}}|$ changes by more than 5 s during the exam,
the UI shows a connectivity notice and re-syncs; `TIME_TAMPER` is recorded. If the server's
`expires_at` has passed on reconnect, the client immediately transitions to `EXPIRED`.

### 6.3 Idempotent submission

1. On entering `SUBMITTING`, the client generates `idempotency_key` (UUIDv7) and persists
   it before the request.
2. `POST /attempts/{id}/submit` includes `X-Idempotency-Key`.
3. Server, in one transaction: locks the attempt; if already non-`IN_PROGRESS`, returns the
   stored receipt; otherwise validates the submitted payload, merges the newest per-item
   drafts, sets status `SUBMITTED`, and writes a `submission_receipt` row.
4. Response is `202 Accepted` with `receipt_code`, `evaluation_job_id`, and `sse_url`.
5. On timeout, the client retries with the **same** key until it receives a receipt; it
   never generates a new key for the same attempt.

Auto-submit on expiry uses the same protocol with the last known draft, and the server
records `submission_reason = TIMER_EXPIRED` for audit.

### 6.4 Submission payload validation

The server MUST reject a submission whose items do not belong to the attempt's assessment,
whose option IDs are not in the item's option set, or whose attachment IDs are not owned
by the attempt. Validation errors are returned as `422` with an item-level error list
(`06 §7`), and the attempt remains `IN_PROGRESS` so the student can correct fixable
issues within the grace window.

---

## 7. Accessibility and performance budgets

| Requirement | Budget / standard |
|---|---|
| Contrast and focus | WCAG 2.2 AA; visible focus ring at all times |
| Keyboard operability | Every action, including math entry and submit, reachable by keyboard |
| Screen reader | Question stem, options, and math spoken; live region for sync status |
| Target size | $\ge 44\times44$ CSS px for touch controls |
| First contentful paint (cold, 3G) | $\le 2.5$ s on a low-end Android reference device |
| Interaction latency | $\le 100$ ms for local state updates |
| Input-to-visible (KaTeX) | $\le 50$ ms for a typical expression |

Accessibility is gated in CI with automated axe checks plus a manual screen-reader pass on
the reference device; a regression that introduces a critical axe violation fails the
build.

---

## 8. Client security

1. **XSS:** student text and uploaded filenames are rendered as text, never HTML. KaTeX
   output is generated from a sanitized AST with `trust: false` and `strict` mode; inline
   `\href` and `\htmlClass` are disabled.
2. **CSP:** a strict policy with nonces for scripts, `object-src 'none'`,
   `base-uri 'self'`, and no `unsafe-eval`. The KaTeX renderer runs without dynamic code
   evaluation.
3. **Attachments:** uploads use presigned URLs with content-type allowlists and size caps;
   the client never executes uploaded content. The server re-validates type and re-encodes
   images to strip metadata (`08 §4`).
4. **Token handling:** access tokens are short-lived and held in memory; refresh tokens are
   `HttpOnly`, `Secure`, `SameSite=Lax` cookies. No token is written to LocalStorage.
5. **Local data:** drafts are stored per attempt and cleared on successful submission;
   shared-device sessions warn the student before leaving a test open.

---

## 9. Client telemetry

| Metric | Use |
|---|---|
| `draft_sync_latency_ms` | Backend write performance from the client's view |
| `draft_sync_failures_total` | Network/offline prevalence |
| `offline_duration_seconds` | Sizing of retry behavior |
| `local_restore_events_total` | Frequency of crash recovery |
| `autosave_lag_seconds` (p95) | How stale the server copy gets |
| `katex_parse_errors_total` | Input subsystem regressions |

No answer content is included in telemetry.

---

## 10. Verification

| Claim | Method | Target |
|---|---|---|
| Zero keystroke loss (QA-3) | 10k randomized drop/kill/reload scenarios, diff final local vs server | 0 lost mutations |
| Sync convergence | Property test over $(seq, device)$ orderings | Identical merged state on both sides |
| Timer correctness | Skew injection $[-30\text{ s}, +30\text{ s}]$, device clock drift | Auto-submit within $\pm 2$ s of true expiry |
| Idempotent submit | Replay submit 20× with same key under packet loss | Exactly one receipt, one state transition |
| Reload recovery | Kill tab mid-typing, reopen | Draft restored with no loss; explicit notice shown |
| Multi-tab safety | Open same attempt in 3 tabs | Single writer; no divergent state |
| Accessibility | axe-core in CI + manual NVDA/VoiceOver pass | 0 critical violations; all flows keyboard-complete |
| XSS | Fuzz stems/answers with markup and `\href` | No script execution; rendered as text |
