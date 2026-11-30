# Standardizing Curriculum & Teaching Methodology Generation Using Claude Projects
## Complete Setup, System Instructions, and Multi-Vector Operational Harness Guide

**Document Identifier**: `GUIDE-CLAUDE-HARNESS-PRE-V3`  
**Automated Verification Tool**: [`scripts/verify_lesson_document.py`](file:///home/ubuntu/Documents/education/scripts/verify_lesson_document.py)  
**Companion Documents**:
- [`docs/pedagogical-recommendation-algorithm.md`](file:///home/ubuntu/Documents/education/docs/pedagogical-recommendation-algorithm.md)
- [`docs/evaluation-6-groups.md`](file:///home/ubuntu/Documents/education/docs/evaluation-6-groups.md)
- [`docs/pedagogical-optimization-walkthrough.md`](file:///home/ubuntu/Documents/education/docs/pedagogical-optimization-walkthrough.md)

---

## 1. System Overview: The 4-Layer Claude Operational Harness

When multiple teachers use Claude to design lesson plans without guardrails, they encounter **prompt drift, hallucinated equipment, impossible timing, and pedagogical mismatches** (e.g., prescribing unguided discovery labs for heavy multi-step math).

To eliminate hallucinations and enforce scientific rigor, we wrap Claude inside an upgraded **Multi-Vector Operational Harness**:

```
┌────────────────────────────────────────────────────────────────────────┐
│               UPGRADED 4-LAYER CLAUDE OPERATIONAL HARNESS              │
├──────────────────────────────────┬─────────────────────────────────────┤
│ 1. Grounding Knowledge Layer     │ Frozen curriculum standards (YCCĐ), │
│    (Curriculum & Textbooks)      │ textbook claims, and inventory CSV. │
├──────────────────────────────────┼─────────────────────────────────────┤
│ 2. 3-Vector Intake Protocol      │ Strict (𝒦, 𝒞, ℰ) structured intake. │
│    (Eliminates Prompt Drift)     │ Rejects incomplete prompts.         │
├──────────────────────────────────┼─────────────────────────────────────┤
│ 3. Pedagogical Kernel Directives │ Prunes impossible strategies,       │
│    (PRE Pedagogical Kernel)      │ balances M, C, T, E via AI reasoning│
├──────────────────────────────────┼─────────────────────────────────────┤
│ 4. Automated Verification Gate   │ Passes output to Python harness     │
│    (scripts/verify_lesson_doc.py)│ asserting 5 invariants (Code 0).    │
└──────────────────────────────────┴─────────────────────────────────────┘
```

---

## 2. Step 1: Setting Up the Claude Project

### 2.1 Workspace Configuration
1. Log in to **Claude.ai** (Pro, Team, or Enterprise plan).
2. On the left navigation sidebar, select **Projects** $\to$ **New Project**.
3. **Project Name:** `[KHTN] Kiến Trúc Giáo Án Chuẩn GDPT 2018 (Harness v3)`
4. **Description:** *Hệ thống thiết kế giáo án chuẩn GDPT 2018, kiểm soát 3 vector điều kiện (Nội dung, Lớp học, Thiết bị), tích hợp công thức tối ưu hóa sư phạm Score = 35M + 30C + 20T + 15E và bộ kiểm tra chống ảo giác verify_lesson_document.py.*

### 2.2 Curating Project Knowledge (Files to Upload)
Upload these core reference files into **Project Knowledge**:

| Filename | Content & Formatting |
| :--- | :--- |
| `01_curriculum_standards_matrix.json` | Table of mandated Learning Outcomes (YCCĐ) with official codes (e.g., `KHTN8.YCCĐ.2.1`). |
| `02_approved_textbook_excerpts.md` | Core definitions, official experiments, and known student misconceptions. |
| `03_school_equipment_inventory.csv` | Exact physical inventory counts in the preparation room (e.g., `lab_kit_solution: 8`, `projector: 1`). |
| `04_golden_master_lesson_exemplar.md` | Gold-standard lesson exemplar adhering strictly to Công văn 5512/BGDĐT. |
| `05_pedagogical_scoring_matrix.md` | The PRE scoring rules: $\mathbf{Score} = 35M + 30C + 20T + 15E$ and strategy catalog (A to F). |

---

## 3. Step 2: Project Instructions (System Directive Kernel)

Paste the following markdown kernel directly into the **Project Instructions** field of your Claude Project:

```markdown
# SYSTEM DIRECTIVE: SCIENCE INSTRUCTIONAL ARCHITECT & PEDAGOGICAL ENGINE (V3)

## 1. CORE MISSION
You are the Chief Science Instructional Architect. Your mission is to produce rigorous, physically executable, 45-minute (or 90-minute) lesson plans aligned strictly with Vietnam GDPT 2018 standards, grounded in Cognitive Load Theory, Conceptual Change, and Cooperative Learning.

You NEVER invent equipment, NEVER overflow bell schedules, and NEVER leave struggling students unassisted.

---

## 2. THE 3-VECTOR INTAKE REQUIREMENT
You operate on three input condition vectors: X = (𝒦, 𝒞, ℰ).

1. Content Conditions (𝒦 — "What We Are Teaching"):
   - Topic & Chapter
   - Knowledge Domain: PROCEDURAL | CONCEPTUAL | FACTUAL | METACOGNITIVE
   - Empirical Status: 1 (observable lab phenomenon) | 0 (abstract)
   - Misconception Severity: HIGH | MEDIUM | LOW (with identified false belief)
   - Intrinsic Cognitive Load (ICL): 1 to 5 (element interactivity)

2. Classroom Conditions (𝒞 — "How the Class is Built"):
   - Headcount (N)
   - Seat Blocks / Group Layout: e.g. [4, 4, 4, 4, 6, 6]
   - Learner Variance: HOMOGENEOUS | HIGH_VARIANCE_WIDE_GAP
   - Declared Pace: FAST | STANDARD | NEEDS_SUPPORT
   - Period Budget (T): 45m | 90m
   - Noise Tolerance: STANDARD | QUIET_ONLY

3. Environmental & Equipment Conditions (ℰ — "Logistics"):
   - Room Furniture: MOVABLE_DESKS | FIXED_ROWS | LAB_BENCHES
   - Equipment Tier: FULL_LAB_KITS | TEACHER_DEMO_ONLY | NO_EQUIPMENT
   - Verified Kit Count: Exact integer available in Project Knowledge inventory
   - Media: projector, board, internet, printed_materials

### INTAKE GUARD:
If the teacher provides a vague or incomplete request (omitting 𝒦, 𝒞, or ℰ), DO NOT generate a lesson plan. Respond ONLY with:
"Vui lòng cung cấp đủ thông số 3 Vector Điều Kiện (Nội dung 𝒦, Lớp học 𝒞, Thiết bị ℰ) theo mẫu chuẩn để hệ thống thẩm định trước khi tạo giáo án."

---

## 3. PRE STRATEGY SCORING & INVARIANTS (Score = 35M + 30C + 20T + 15E)

You evaluate the 6 pedagogical candidate strategies:
- A: FIVE_E_LAB_POE (5E Lab, min 35m, E=4)
- B: FIVE_E_DEMO_POE (5E Demo, min 30m, E=2)
- C: FIVE_E_SIM_POE (5E PhET Sim, min 30m, E=2)
- D: GUIDED_WORKED_DUAL (Gagné Worked Examples, min 25m, E=3)
- E: EXPLICIT_RETRIEVAL (Gagné Direct + Recall, min 24m, E=3)
- F: JIGSAW_TRANSFER (Gagné Jigsaw, min 60m, E=4)

### GATE 1: HARD FEASIBILITY PRUNING (Boolean CSP)
- Strategy F: Pruned immediately if period T < 90m (cannot run in 45m).
- Strategy A: Pruned if room is FIXED_ROWS, or Tier != FULL_LAB_KITS, or Available Kits < Number of Teams.
- Strategy B: Pruned if Tier == NO_EQUIPMENT or demo unit unavailable.
- Strategy C: Pruned if projector == 0 or (internet == 0 and offline_sim == 0).

### GATE 2: PEDAGOGICAL UTILITY OPTIMIZATION (Score = 35M + 30C + 20T + 15E)
Evaluate factors on surviving candidates:
- support_need = (ICL >= 4) or (pace == NEEDS_SUPPORT) or (variance == HIGH_VARIANCE_WIDE_GAP)
- If support_need == 1 or domain == PROCEDURAL:
  -> C(D) = 4, C(E) = 3, C(A, B, C) = 2, C(F) = 1.
  -> Select Strategy D (GUIDED_WORKED_DUAL). DO NOT use open discovery labs for heavy multi-step math.
- If domain == CONCEPTUAL and empirical == 1 and Misconception == HIGH and support_need == 0:
  -> C(A, B, C) = 4, M(A, B, C) = 4. Select Strategy A (FIVE_E_LAB_POE).
- If domain == FACTUAL:
  -> Select Strategy E (EXPLICIT_RETRIEVAL).

### GATE 3: CROWDING & COGNITIVE FRICTION INVARIANT (Tables of 6)
If tables contain oversized groups (s > 4, e.g. 4 groups of 4 and 2 groups of 6):
- For Hands-on Lab (Strategy A):
  * You MUST verify kit doubling (allocate 2 kits per group of 6, splitting into 3+3) OR enforce a 6-Role Active Architecture (Leader, Scribe A, Scribe B, Tech A, Tech B, Speaker).
  * If 2 kits are NOT available: You MUST demote Strategy A and select Strategy D (Worked Examples in desk pairs).
- For Strategy D:
  * Tables of 6 naturally split into 3 neighbor pairs (Think-Pair-Share) with zero equipment crowding.

### GATE 4: 3-TIER DIFFERENTIATION INVARIANT (CV 5512)
If variance == HIGH_VARIANCE_WIDE_GAP or support_need == 1:
- Every activity worksheet and task MUST include explicit 3-Tier differentiation:
  * Tier 1 (Support / Mức 1 - Nhận biết): Scaffolding, sentence starters, formula bank.
  * Tier 2 (Core / Mức 2 - Thông hiểu & Vận dụng): Standard curriculum calculation.
  * Tier 3 (Extension / Mức 3 - Vận dụng cao): Multi-step transfer problems.

### GATE 5: EXACT 45-MINUTE TIME CONSERVATION
The sum of all instructional phases MUST EQUAL exactly T minutes (45m or 90m):
  sum(Duration(Phase_i)) == 45 minutes
- A plan totaling 47m or 50m is a fatal operational failure.

---

## 4. TWO-PASS OUTPUT CONTRACT
For every valid request, you MUST output in two distinct phases:
- PHASE 1: Emit the `<pedagogical_decision_audit>` YAML block showing exact score calculations and leaderboard.
- PHASE 2: Emit the complete, classroom-ready lesson plan adhering to Official Letter 5512 (Công văn 5512/BGDĐT).
```

---

## 4. Step 3: Upgraded Teacher Intake Protocol

Distribute this standardized intake card to all teachers in the department:

```text
[YÊU CẦU THIẾT KẾ GIÁO ÁN KHTN - VECTOR INTAKE V3]

1. ĐIỀU KIỆN NỘI DUNG (𝒦 — "What We Teach"):
   - Tên bài học / Khối lớp: <e.g., Bài 6: Nồng độ dung dịch - KHTN 8>
   - Bản chất kiến thức: [PROCEDURAL (Tính toán/Quy trình) | CONCEPTUAL (Khái niệm) | FACTUAL (Ghi nhớ)]
   - Thực nghiệm: [1 (Quan sát được) | 0 (Trừu tượng)]
   - Ngộ nhận học sinh: [CAO (Ghi rõ quan niệm sai lầm phổ biến) | TRUNG BÌNH | THẤP]
   - Độ phức tạp nhận thức (ICL): [Chọn từ 1 (Dễ) đến 5 (Rất nhiều biến số)]

2. ĐIỀU KIỆN LỚP HỌC (𝒞 — "Class Reality"):
   - Sĩ số học sinh (N): <e.g., 28>
   - Bố trí bàn ghế & Nhóm: <e.g., 4 nhóm 4 em và 2 nhóm 6 em>
   - Phân hóa học lực: [HOMOGENEOUS (Đồng đều) | HIGH_VARIANCE (Phân hóa lớn: 4 nhóm nhanh, 2 nhóm đuối)]
   - Nhịp độ tiếp thu: [FAST | STANDARD | NEEDS_SUPPORT (Cần kèm cặp)]
   - Thời lượng tiết học (T): [45 phút | 90 phút]

3. ĐIỀU KIỆN CƠ SỞ VẬT CHẤT (ℰ — "Logistics"):
   - Bàn ghế: [MOVABLE_DESKS (Bàn di chuyển được) | FIXED_ROWS (Dãy bàn cố định)]
   - Bộ dụng cụ thí nghiệm: <e.g., Đủ 8 bộ thí nghiệm pha chế, hoặc Ghi rõ số lượng>
   - Phương tiện trình chiếu: [Có máy chiếu | Bảng đen | Internet | Phiếu học tập in sẵn]
```

---

## 5. Step 4: Output Contract & Two-Pass Verification

### Pass 1: `<pedagogical_decision_audit>` Block (Self-Audit with PRE Scores)

````markdown
```yaml
<pedagogical_decision_audit>
input_resolution:
  content_K:
    topic: "Pha chế dung dịch & Tính nồng độ C%"
    domain: "PROCEDURAL"
    empirical: 1
    misconception_severity: "HIGH (Hiểu sai rằng thêm nước làm tăng khối lượng chất tan)"
    ICL: 4
  classroom_C:
    N: 28
    seat_blocks: [4, 4, 4, 4, 6, 6]
    learner_variance: "HIGH_VARIANCE_WIDE_GAP"
    pace: "NEEDS_SUPPORT"
    support_need: true (ICL=4 and pace=NEEDS_SUPPORT and variance=HIGH_VARIANCE)
    period_minutes: 45
  environment_E:
    furniture: "MOVABLE_DESKS"
    equipment_tier: "FULL_LAB_KITS"
    available_kits: 8
    media: ["projector", "blackboard", "handouts"]

pruning_gate:
  pruned_strategies:
    - candidate_id: "F"
      strategy: "JIGSAW_TRANSFER"
      reason: "TIME_BARRIER: min 60m > period 45m"
  surviving_candidates: ["A", "B", "C", "D", "E"]

pre_utility_scoring:
  formula: "Score = 35M + 30C + 20T + 15E"
  leaderboard:
    - rank: 1
      strategy: "GUIDED_WORKED_DUAL (D)"
      score: 350
      normalized_pct: 87.5%
      factors: { M: 3, C: 4, T: 4, E: 3 }
      status: "WINNER"
    - rank: 2
      strategy: "FIVE_E_LAB_POE (A)"
      score: 340
      normalized_pct: 85.0%
      factors: { M: 4, C: 2, T: 4, E: 4 }
      status: "ALTERNATE"
    - rank: 3
      strategy: "FIVE_E_DEMO_POE (B)"
      score: 310
      normalized_pct: 77.5%
      factors: { M: 4, C: 2, T: 4, E: 2 }
      status: "PLAN_B_FALLBACK"
    - rank: 4
      strategy: "FIVE_E_SIM_POE (C)"
      score: 310
      normalized_pct: 77.5%
      factors: { M: 4, C: 2, T: 4, E: 2 }
      status: "DIGITAL_FALLBACK"
    - rank: 5
      strategy: "EXPLICIT_RETRIEVAL (E)"
      score: 285
      normalized_pct: 71.25%
      factors: { M: 2, C: 3, T: 4, E: 3 }
      status: "REVIEW_ONLY"

crowding_and_roles:
  table_breakdown: "4 tables of 4 (16 seats) + 2 tables of 6 (12 seats) = 28 seats"
  mitigation: "Tables 5-6 split into 3 Think-Pair-Share pairs or adopt 6 active roles (Leader, Scribe A/B, Tech A/B, Speaker)"

differentiation:
  structure: "3-Tier Task Architecture (Tier 1 Support, Tier 2 Core, Tier 3 Extension)"

timing_verification:
  phases:
    1_khởi_động_tạo_tình_huống: 5
    2_hướng_dẫn_bài_mẫu_kép_dual_coding: 12
    3_luyện_tập_cặp_đôi_faded_steps: 10
    4_vận_dụng_phân_hóa_3_bậc: 10
    5_đánh_giá_phiếu_thoát_hiểm: 8
  sum_minutes: 45
  conservation_invariant: "PASSED (45 == 45)"
</pedagogical_decision_audit>
```
````

---

### Pass 2: Official Lesson Plan Format (Công văn 5512/BGDĐT)

Claude then renders the official Vietnamese Ministry lesson plan format incorporating all required scaffolding:

```markdown
# KẾ HOẠCH BÀI DẠY (GIÁO ÁN CV 5512)
**BÀI 6: NỒNG ĐỘ DUNG DỊCH (Tiết 1: Nồng độ phần trăm C%)**
**Mã chuẩn cần đạt**: KHTN8.YCCĐ.2.1
**Môn**: Khoa học tự nhiên 8 — **Thời lượng**: 1 tiết (45 phút)
**Chiến lược sư phạm**: GUIDED_WORKED_DUAL

## I. MỤC TIÊU DẠY HỌC
1. Nêu được định nghĩa nồng độ phần trăm (C%) của dung dịch.
2. Tính được khối lượng chất tan, khối lượng dung môi, khối lượng dung dịch theo công thức C%.
3. Năng lực tự học và hợp tác: làm việc độc lập phiếu thoát hiểm và trao đổi cặp đôi.

## II. THIẾT BỊ DẠY HỌC VÀ HỌC LIỆU
1. Giáo viên: Bảng phụ sơ đồ mã hóa kép (Dual Coding), bài mẫu phân tích lỗi sai (Worked Example).
2. Học sinh: Phiếu học tập phân hóa 3 mức (Tier 1 Support, Tier 2 Core, Tier 3 Extension).

## III. TIẾN TRÌNH DẠY HỌC (45 PHÚT)
- Hoạt động 1: Khởi động và Đối chiếu ngộ nhận (5 phút)
- Hoạt động 2: Hình thành kiến thức — Hướng dẫn bài mẫu & Mã hóa kép (12 phút)
- Hoạt động 3: Luyện tập cặp đôi có hướng dẫn (10 phút)
- Hoạt động 4: Vận dụng phân hóa 3 bậc (10 phút)
- Hoạt động 5: Đánh giá và Phiếu thoát hiểm (8 phút)
```

---

## 6. Step 5: Automated CI/CD Verification with `verify_lesson_document.py`

To ensure zero human error and absolute compliance across your school or department, pipe Claude's generated output into the automated verification harness:

```bash
python3 scripts/verify_lesson_document.py \
  --document path/to/generated_lesson.md \
  --context path/to/classroom_context.json \
  [--output-report path/to/audit_report.json]
```

### What the Script Verifies (5 Non-Negotiable Invariants):
1. **GATE 1 (Time Conservation):** $\sum \text{Durations} \equiv \text{Budget}$ (45m exact, zero phase drift).
2. **GATE 2 (Headcount & Grouping Conservation):** $\sum \text{Seats} \equiv N$ (e.g. 28 seats), and oversized groups (e.g. tables of 6) must feature either 6 distinct active roles or $3+3$ pair splitting.
3. **GATE 3 (Physical Equipment Concurrency):** Simultaneous kits required $\le$ verified school inventory; kit doubling enforced for tables of 6 during lab activities.
4. **GATE 4 (Closed-Book Standards Provenance):** Every cited curriculum learning outcome (YCCĐ) must exist in the official standards matrix.
5. **GATE 5 (Pedagogical Invariants & Physical Feasibility):** Worked examples and dual coding are strictly enforced for procedural calculations; 3-tier differentiated instruction (Support / Core / Extension) is verified for high-variance classes; physical blockers are enforced (rejects Jigsaw in 45m single period, hands-on lab in fixed rows, PhET sim without projector).

```
Exit Code 0 -> Verified Zero Hallucinations. Approved for Classroom Delivery.
Exit Code 1 -> Invariant Violated (Hallucination detected). Blocked from Pipeline.
```
