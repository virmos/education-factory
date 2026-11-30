# UX FLOWS — Web Science

**Status**: Draft; gauntlet complete
**Audience**: Product, design, frontend, content
**Principles**: one web, two doors; observe before explain; no grades; mobile
first; accessible by default; honest about uncertainty.

---

## 1. Entry: two doors, one design language

The home page asks one question, not five.

```
┌──────────────────────────────────────────────┐
│  Chạm Học Tò Mò                              │
│  Luyện khoa học bằng hiện tượng, không bằng  │
│  điểm số.                                    │
│                                              │
│  ┌──────────────────┐  ┌──────────────────┐  │
│  │ Tôi học theo sách│  │ Tôi tự luyện     │  │
│  │ trên lớp         │  │ theo chủ đề      │  │
│  │                  │  │                  │  │
│  │ [Nhập mã lớp]    │  │ [Chọn khối] [Chọn│  │
│  │                  │  │  mạch kiến thức] │  │
│  └──────────────────┘  └──────────────────┘  │
│                                              │
│  Học sinh không cần tài khoản để bắt đầu.    │
└──────────────────────────────────────────────┘
```

- Both doors use the same typography, cards, and focus ring.
- "Khối" means grade band on the open side; "lớp" means classroom and appears only
  beside the class code. The two words are never used as synonyms.
- Below the fold: one sample phenomenon, a three-line explanation of how practice
  works, and a privacy note.

### 1.1 Entry decision table

| User state | Primary door | What they see next |
|---|---|---|
| Has a class code | Class | Class confirmation, assignment list |
| School SSO | Class | Class list, assignment list |
| No class, knows a topic | Open | Grade + domain picker |
| No class, no topic | Open | Short interest picker (3 questions) |
| Returning guest | Open | Resume card with last concept |
| Returning class learner | Class | Assigned + recently practised |

---

## 2. Class Path

### 2.1 Learner journey

1. **Join**: enter the class code and the learner's per-learner PIN, or use school
   SSO. Only after both are valid does the learner see their own name and
   assignment; the roster is never listed to a code-only visitor. A wrong code or
   PIN gives the same neutral error, not a list of classes or names.
2. **Home**: today's assignment card, due date, estimated minutes, one "Tiếp tục"
   button. No leaderboard, no streak pressure.
3. **Session**: item 1 of N, unit name, book page reference if available, progress
   without a percentage score.
4. **Answer**: choose, type, or build; save state is visible ("Đã lưu").
5. **Offline**: a banner says "Đang ngoại tuyến — câu trả lời được lưu trên máy";
   the learner can continue. On reconnect, "Đã đồng bộ".
6. **Submit**: confirmation shows unanswered items; the learner can go back.
7. **Result**: concept bands, one strength, one next step, three actions.
8. **Ask**: question composer with optional photo.

### 2.2 Teacher journey

1. **Classes**: list with grade, learner count, last activity.
2. **Assign**: choose a unit or phenomenon, preview the item mix by archetype,
   set due date and formative/summative mode, publish.
3. **Insights**: formative concept bands labelled "Tín hiệu luyện tập — không phải
   điểm", common misconceptions, completion, and the review queue. No child ranking.
4. **Review**: one response at a time, rubric criteria, evidence quotes, approve or
   return with a comment.
5. **Answer questions**: learner questions filtered by class, with a suggested
   answer and a "not a science question" reason.

The teacher never sees a ranked list of children. The class view is aggregate by
default; individual drill-down requires a deliberate click and is logged.

---

## 3. Open Path

### 3.1 Learner journey

1. **Khối**: 1–5 from a one-tap picker, not a dropdown; the pilot defaults to
   Khối 4. The list is data-driven from published content, not hardcoded.
2. **Domain**: Life Science, Physical Science, Earth and Space, Inquiry.
3. **Diagnostic**: 8–12 items, no timer, "Không chấm điểm" label.
4. **Map**: concepts grouped by "Vững", "Đang hình thành", "Chưa đủ dữ liệu".
   Each concept card states whether a phenomenon is available.
5. **Practice**: if the concept has a published phenomenon, the first screen is
   the Observe step, then the adaptive items; otherwise items start directly. The
   learner can switch to another concept without losing the session.
6. **Result**: same result surface as the class path, with "not teacher-reviewed"
   labels on AI feedback.
7. **Save progress**: optional account; the merge is explained in one sentence.

The open path is phenomenon-first where content exists. The diagnostic may use
items with a phenomenon context, but the full observe/explain player starts only
after the learner chooses a concept; it is not a forced tutorial.

### 3.2 Guest constraints

- No name, email, or phone required.
- Progress lives on the device and server against a guest id. If cookies are
  cleared, the guest progress is lost; the UI says this before practice starts and
  offers an optional account.
- A photo question requires an active photo consent and, where required, guardian
  consent; if either is absent, the photo path is disabled and the text path
  remains.
- Guest data expires after 12 months; the privacy page states this.

---

## 4. Session screen anatomy

```
┌──────────────────────────────────────────────┐
│ ← Thoát          Sinh học 8 · Unit 2   1/10  │
│                                              │
│  ┌────────────────────────────────────────┐  │
│  │  Hiện tượng: Vì sao lá trên cùng lại   │  │
│  │  nhận nhiều ánh sáng hơn?               │  │
│  │  [image with caption and alt]           │  │
│  └────────────────────────────────────────┘  │
│                                              │
│  Câu hỏi: Quan sát nào dưới đây là bằng     │
│  chứng trực tiếp cho việc lá hấp thụ ánh    │
│  sáng?                                       │
│                                              │
│  ○ A. ...                                    │
│  ○ B. ...                                    │
│  ○ C. ...                                    │
│  ○ D. ...                                    │
│                                              │
│  [Ghi chú của em]                            │
│                                              │
│  Đã lưu trên máy        [Câu tiếp theo →]    │
└──────────────────────────────────────────────┘
```

Rules:

- The item type determines the control, but the layout is stable: context, stem,
  response, save state, next.
- The book/unit reference is visible but not dominant.
- A "?" help control opens a concept card, not the answer.
- The next button is disabled until a valid answer exists, with an inline reason.
- Leaving the session requires confirmation; answers are saved.

### 4.1 Save-state language

| State | Copy | Visual |
|---|---|---|
| Saving | "Đang lưu…" | subtle pulse |
| Saved locally | "Đã lưu trên máy" | check |
| Synced | "Đã đồng bộ" | check |
| Offline | "Ngoại tuyến — vẫn tiếp tục được" | cloud-off |
| Conflict | "Đã khôi phục câu trả lời mới nhất" | info |
| Error | "Chưa lưu được. Thử lại." | retry button |

Never show "Đã nộp" unless the server has persisted the submission.

---

## 5. Phenomenon player

The player is a four-step sequence, not a media carousel.

### Step 1 — Observe

```
┌──────────────────────────────────────────────┐
│ 1/4 Quan sát                                 │
│ [image or short video with captions]         │
│                                              │
│ Em nhìn thấy gì?                             │
│ • ...                                        │
│ • ...                                        │
│ [Thêm điều em nhận ra]                       │
│                                              │
│ Gợi ý: điều gì thay đổi? điều gì giữ nguyên?│
└──────────────────────────────────────────────┘
```

- The media is the anchor; the prompt is specific to the phenomenon.
- Hotspot taps are optional; the text note is always available.
- No answer is revealed.

### Step 2 — Wonder

```
Em tự hỏi điều gì?
[ __________________________________________ ]
[ __________________________________________ ]

Gợi ý: bắt đầu bằng "Vì sao…", "Điều gì xảy ra nếu…"
[Lưu câu hỏi]  [Để sau]
```

- Questions are saved as drafts, unscored.
- A "question quality" hint appears only after the learner asks for it, not as a
  grade.

### Step 3 — Explain

```
Giải thích của em
Claim:    [ ______________________________ ]
Evidence: [ chọn dữ liệu/ quan sát ] [_____]
Reasoning:[ ______________________________ ]

Từ khóa: năng lượng, truyền nhiệt, cách nhiệt
[Concept card]  [Nguồn: trang 42–43]
```

- The mechanism is hidden until the learner writes a claim.
- The concept card is a side panel, not a replacement for the learner's attempt.
- A CER rubric is visible in plain language: claim, evidence, reasoning, precision.

### Step 4 — Transfer

```
Một hiện tượng khác
[new image or short scenario]
Điều gì sẽ xảy ra? Vì sao?
[ ______________________________ ]
```

- Transfer is a new context, not a repeat of the same question.
- The learner can compare their explanation with a model answer after submitting.

### 5.1 Media behavior

| Condition | Behavior |
|---|---|
| Fast network | Best derivative, video with captions |
| Slow network | Poster, then image; video only on tap |
| Media failure | Text description and poster; item remains answerable |
| Reduced motion | No autoplay, no parallax, static first frame |
| Screen reader | Alt text + transcript + described observations |
| Keyboard only | All controls reachable; focus order follows the steps |

Decorative images are not allowed. Every media item must have an observation
purpose and alt text.

---

## 6. Result and advice

### 6.1 Result anatomy

```
┌──────────────────────────────────────────────┐
│ Kết quả luyện tập                            │
│ 6 câu · 8 phút · không tính điểm             │
│                                              │
│ Em đang vững                                 │
│ ✓ Dòng năng lượng                            │
│                                              │
│ Em cần củng cố                               │
│ ! Truyền nhiệt — 2 quan sát, chưa đủ để kết  │
│   luận.                                      │
│                                              │
│ Việc tiếp theo                               │
│ 1. Đọc trang 42–43 (5 phút)                  │
│ 2. Thử một tình huống mới (8 phút)           │
│ 3. Đặt câu hỏi của em (6 phút)               │
│                                              │
│ [Bắt đầu]                                    │
└──────────────────────────────────────────────┘
```

Rules:

- No score, rank, percentile, or comparison.
- A strength line appears only for a concept with at least three distinct items.
  Below that, the copy is "Bắt đầu tốt" and no mastery band is shown.
- Strengths are specific, not generic praise.
- A concept with fewer than three distinct item observations says so.
- Each action states why it was chosen, in one sentence.
- Actions are buttons, not links to a generic chapter.

### 6.2 Advice card rules

| Type | Card content | Fallback |
|---|---|---|
| `RE_READ` | Page range or concept card, 3 guiding questions, one check | "Chưa có trang sách cho phần này" + concept card |
| `EXTEND` | One transfer phenomenon or item, why it is harder | "Em đã thử hoạt động này" + another |
| `ASK` | Question starter and optional photo | Text-only composer |
| `DIAGNOSE` | One short probe, no mastery claim | "Làm 3 câu để hiểu rõ hơn" |

- At most three cards; one per type.
- Completed actions collapse to "Đã làm" and do not reappear for 14 days.
- A teacher can add a class instruction above the cards; it does not replace them.

---

## 7. Photo question

### 7.1 Entry

- From the result `ASK` action, or from a concept page.
- Copy: "Em chụp một hiện tượng và hỏi điều em tò mò. Không chụp mặt người."
- A text-only path is always visible.

### 7.2 Capture and consent

1. Explain what happens: "Ảnh được kiểm tra an toàn, xoá vị trí, và chỉ dùng để
   gợi ý câu hỏi."
2. Age/consent gate where required.
3. Camera or file picker; client compresses to ≤ 2048 px and strips metadata.
4. Upload with progress; the learner can cancel.
5. Moderation state: "Đang kiểm tra ảnh…" with a bounded wait. A detected face
   rejects the image; the first release does not crop.

### 7.3 Result

```
Ảnh của em
[thumbnail]

Em có thể quan sát
• ...
• ...

Có thể liên quan đến
[Khái niệm A] [Khái niệm B]

Câu hỏi gợi ý (AI, chưa được giáo viên xem)
1. Vì sao ...?  [Chọn]
2. Điều gì xảy ra nếu ...? [Chọn]
3. ... [Chọn]

[Viết câu hỏi của em]
```

- The observations are non-identifying and uncertainty-labelled.
- The learner must choose or edit a question; the system does not save an AI
  question as the learner's own without confirmation.
- The teacher answer is optional and labelled.

### 7.4 Rejection

- Unsafe or unreadable: "Ảnh này chưa dùng được. Em có thể thử ảnh khác hoặc viết
  câu hỏi bằng chữ."
- Never explain which classifier fired or whether a face was detected.
- A repeat attempt is rate-limited; the text path remains.

---

## 8. Teacher review

```
┌──────────────────────────────────────────────┐
│ Review · 5 đang chờ                          │
│ Em A · Câu 3 · Giải thích hiện tượng         │
│                                              │
│ [Bài làm]                                    │
│ "Nhiệt truyền từ thìa sang nước..."          │
│                                              │
│ Tiêu chí            Điểm   Bằng chứng        │
│ Claim               1/1    "nhiệt truyền..." │
│ Evidence            2/2    "thìa nóng lên"   │
│ Reasoning           0/2    thiếu cơ chế       │
│ Precision           1/1    có đơn vị          │
│                                              │
│ [Nhận xét cho học sinh]                      │
│ [Duyệt] [Trả lại để sửa]                     │
└──────────────────────────────────────────────┘
```

- The rubric and the learner's text are side by side.
- Each criterion shows the evidence quote that supports the score.
- "Duyệt" requires a confirmation because it admits evidence to the assessment
  track.
- The comment is written to the learner, not about the learner.
- A keyboard-only reviewer can complete the queue without a mouse.

---

## 9. Studio and import

1. **Upload**: drag a DOCX/XLSX/CSV or choose a Google Forms export.
2. **Map**: show detected columns and let the reviewer correct them.
3. **Validate**: a table of rows with rule codes; blocking errors first.
4. **Review**: candidate preview with source span, answer key, concept, archetype,
   and rights status.
5. **Publish**: only after approval and rights clearance; show the public
   visibility decision explicitly.
6. **Coverage**: a matrix of outcomes × archetypes; uncovered cells are visible.

The studio never auto-publishes. A candidate that passes all validators still
requires a named reviewer.

---

## 10. Accessibility and low bandwidth

| Requirement | Implementation |
|---|---|
| WCAG 2.2 AA | Contrast ≥ 4.5:1 body text, 3:1 large; visible focus; 44 px targets |
| Keyboard | Logical order, no traps, skip link, Escape closes dialogs |
| Hotspot / drag | Every hotspot has a list or keyboard alternative; no drag-only action |
| Media | Captions and transcript; no autoplay audio; video preload is off |
| Data saver | Honor `Save-Data`; poster first; no video download until tap |
| Screen reader | One `h1`, landmark regions, live region for item changes, alt text |
| Motion | `prefers-reduced-motion` disables non-essential motion |
| Language | `lang="vi"` on the page; English terms marked `lang="en"` |
| Errors | Field-level text, not color alone; focus moves to the first error |
| Zoom | 200% browser zoom reflows without horizontal scroll |
| Offline | App shell cached; answers in IndexedDB; retry with backoff |
| Slow network | Poster first, video on demand; total item payload ≤ 300 KB excluding media |

A learner must be able to complete a full session with images blocked, JavaScript
enabled, and a screen reader. The text fallback is not a degraded afterthought; it
is a supported path.

---

## 11. Empty, loading, error, and offline states

| Surface | Empty | Loading | Error | Offline |
|---|---|---|---|---|
| Open catalogue | "Chưa có chủ đề cho lớp này" + suggest another grade | Skeleton cards | "Không tải được. Thử lại." | Cached catalogue with a timestamp |
| Class home | "Chưa có bài tập" + code to join | Skeleton | "Không mở được lớp." | Last assignment cached |
| Session | n/a | Item skeleton | "Không tải được câu này." + retry | Local answers, banner |
| Result | "Chưa đủ dữ liệu" + probe | Progress with steps | "Chưa tính xong." + poll | "Sẽ hiện khi có mạng." |
| Photo | n/a | "Đang kiểm tra ảnh…" | Neutral rejection | Upload queued |
| Teacher review | "Không có bài chờ" | Queue skeleton | "Không tải được hàng đợi." | Read-only last queue |

No surface shows a blank page or a raw error code.

---

## 12. Copy and tone

| Context | Prefer | Avoid |
|---|---|---|
| Result | "Em đang vững phần này" | "Em đạt 82%" |
| Weak concept | "Cần thêm dữ liệu để kết luận" | "Em yếu phần này" |
| AI output | "Gợi ý của AI, chưa được giáo viên xem" | "Đáp án đúng" |
| Photo rejection | "Ảnh này chưa dùng được" | "Ảnh bị chặn vì có mặt người" |
| Offline | "Vẫn tiếp tục được" | "Mất kết nối" |
| Teacher review | "Duyệt và ghi nhận" | "Chấm điểm vĩnh viễn" |

Vietnamese is the primary language; English science terms are kept where they are
the taught vocabulary. Copy is short, specific, and never blames the learner.

---

## 13. Anti-patterns

1. A leaderboard, streak, or XP that pressures practice.
2. A percentage mastery below three distinct item observations.
3. A generic "review the chapter" recommendation.
4. Decorative media with no observation prompt.
5. A photo flow that explains which safety classifier fired.
6. A public profile or learner-to-learner messaging.
7. An AI answer presented as a teacher answer.
8. A teacher dashboard that ranks children.
9. A modal that traps focus or a dialog without a name.
10. A "next" button that silently drops an unsaved answer.
