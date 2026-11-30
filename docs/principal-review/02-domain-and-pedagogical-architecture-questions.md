# 02. Domain & Pedagogical Architecture Questions

**Author:** Principal Systems Architect & Engineering Lead  
**Scope:** KHTN GDPT 2018 Domain, Educational Data Governance, MOET Regulations, and Legal Frameworks  
**Target Repository:** `khtn-evidence-assistant`  

---

## 1. Domain & Pedagogical Overview

The system addresses the educational transition mandated by Vietnam's **Chương trình Giáo dục phổ thông (GDPT) 2018**, specifically the integrated Natural Science (**Khoa học Tự nhiên - KHTN**) subject for lower-secondary grades (THCS, Grades 6–9). 

Historically, Vietnamese middle schools taught Physics, Chemistry, and Biology as three separate subjects taught by distinct subject specialists. Under GDPT 2018, these disciplines are merged into a single integrated subject (KHTN), demanding interdisciplinary teaching, competency-based assessment (**Thông tư 22/2021/TT-BGDĐT**), and standardized lesson planning (**Công văn 5512/BGDĐT-GDTrH**).

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    GDPT 2018 KHTN COMPETENCY MATRIX                     │
├────────────────────┬────────────────────────────┬───────────────────────┤
│ 1. Nhận thức KHTN   │ 2. Tìm hiểu tự nhiên       │ 3. Vận dụng kiến thức │
│ (Cognitive / Recall│ (Scientific Investigation  │    kĩ năng đã học     │
│  & Understanding)  │  & Experimentation)        │ (Real-world / Problem │
│                    │                            │  Solving Application) │
└────────────────────┴────────────────────────────┴───────────────────────┘
                                   │
                                   ▼
        ┌───────────────────────────────────────────────────┐
        │  Prerequisite Graph (Curriculum DAG Traversal)   │
        │  e.g., Math 6-7 Ratios & Equations               │
        │         │                                         │
        │         ▼                                         │
        │        KHTN 8: Chemical Equations & Stoichiometry │
        │         │                                         │
        │         ▼                                         │
        │        KHTN 8: Solution Concentration (C%, CM)    │
        └───────────────────────────────────────────────────┘
```

---

## 2. Regulatory & Legal Landscape Analysis

### 2.1 Thông tư 22/2021/TT-BGDĐT (Đánh giá học sinh THCS và THPT)
- **The Regulation:** Defines regular assessment (*đánh giá thường xuyên*) and periodic assessment (*đánh giá định kì*). Regular assessment combines qualitative feedback (spoken or written remarks) with numerical marks.
- **The Misconception:** The original project premise assumed teachers are legally obligated to produce individualized continuous qualitative essays for 400+ students each week. In reality, Thông tư 22 mandates regular assessment through diverse methods (oral questions, short exercises, lab experiments, group projects), but does not mandate automated written essays for every student every lesson.
- **System Realism:** The software's true value proposition is **longitudinal evidence continuity across co-teachers**, not automated compliance generation.

### 2.2 Quyết định 3588/QĐ-BGDĐT (Textbook Unification for 2026–2027)
- On December 26, 2025, the Ministry of Education and Training (MOET) issued **Decision 3588/QĐ-BGDĐT**, selecting **"Kết nối tri thức với cuộc sống"** (Publishing House of Vietnam Education) as the single, unified nationwide textbook series starting in the 2026–2027 academic year.
- **Architectural Consequence:** The earlier engineering requirement to parse and vectorize three disparate textbook series ("Cánh Diều", "Chân trời sáng tạo", "Kết nối tri thức") has been superseded. The system must anchor its knowledge graph directly to official GDPT 2018 learning outcomes (*Yêu cầu cần đạt*), using "Kết nối tri thức" as the versioned reference edition.

### 2.3 Công văn 5512/BGDĐT-GDTrH (Lesson Plan Standardization)
- Official lesson plans (*Giáo án / Kế hoạch bài dạy*) in Vietnam must follow the strict 4-activity structure:
  1. **Hoạt động 1: Mở đầu / Khởi động** (Introduction / Hook / Engagement - 5-7 mins)
  2. **Hoạt động 2: Hình thành kiến thức mới** (New Knowledge Construction - 20-25 mins)
  3. **Hoạt động 3: Luyện tập** (Practice & Consolidation - 10-12 mins)
  4. **Hoạt động 4: Vận dụng** (Application / Extension / Homework - 3-5 mins)
- In [`024_lesson_plan_generator.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/024_lesson_plan_generator.sql#L48-L60), the schema enforces `learning_activities` duration bounds and ordinal constraints (1 to 18 activities). This aligns well with Công văn 5512, but assumes rigid classroom time management.

### 2.4 Personal Data Protection Law (Law 91/2025/QH15 & Decree 356/2025/NĐ-CP)
- Effective January 1, 2026, Vietnam enforces comprehensive personal data protection laws.
- **Children's Data Protection:** Processing personal data of children under 16 years old requires explicit, verifiable consent from parents or legal guardians. Educational assessments, written answers, handwriting scans, and teacher qualitative remarks constitute sensitive student profiles.
- **Data Subject Rights:** Mandatory support for right-to-be-forgotten / data erasure without corrupting historical aggregate class analytics.

### 2.5 High-Risk AI Regulations (Vietnam AI Law, Decision 33/2026/QĐ-TTg & Decree 142/2026/NĐ-CP)
- **The Legal Trap:** Decision 33/2026/QĐ-TTg explicitly classifies AI systems used in education for **automated testing, student grading, ranking, or behavioral evaluation** as **HIGH-RISK AI**.
- **The Implication:** Under Decree 142/2026/NĐ-CP, high-risk educational AI systems cannot be deployed into public or private schools without:
  1. Formal provider risk assessment and filing with the relevant Ministry.
  2. Independent conformity certification.
  3. Continuous human oversight guarantees (human-in-the-loop).
  4. Traceable training data lineage and bias evaluations.
- Although the codebase brands itself as an "assistant" with teacher review, the existence of automatic scoring ([`auto_approve`](file:///home/ubuntu/Documents/education/src/khtn/domain/semantic_evaluator.py#L17) in `student_evaluations`) exposes the platform to immediate regulatory sanctions if piloted without MOET conformity clearance.

---

## 3. Principal Engineer Domain Questions

The following questions must be addressed by product management, curriculum architects, and legal counsel prior to any live pilot deployment.

### Category A: Pedagogical Validity & Knowledge Graph Soundness

1. **Prerequisite Graph Causality vs. Correlation:**
   > In [`curriculum.py`](file:///home/ubuntu/Documents/education/src/khtn/domain/curriculum.py#L17-L42), `_paths` finds the shortest prerequisite chain in the graph (e.g. from Grade 8 Chemical Equation Balancing back to Grade 6 Fractions). If a student fails a Stoichiometry problem, on what empirical basis does the system attribute the failure to an unmastered Grade 6 fraction prerequisite rather than a simple arithmetic slip, reading comprehension difficulty, or lack of attention in class? How does the system avoid misleading teachers with false prerequisite blame?

2. **Handling Sparse Observational Data:**
   > A typical Vietnamese secondary teacher teaches 19 periods per week across 4 to 8 classes, interacting with 150 to 350 students ([Thông tư 05/2025/TT-BGDĐT](https://xaydungchinhsach.chinhphu.vn/toan-van-thong-tu-05-2025-tt-bgddt-quy-dinh-che-do-lam-viec-doi-voi-giao-vien-pho-thong-du-bi-dai-hoc-119250311185323893.htm)). In a 45-minute lesson, a teacher can realistically log observations for at most 2–4 students. When 95% of a student's knowledge graph nodes have zero recorded observations, how does the system distinguish between *"insufficient evidence"* and *"competency demonstrated"* without producing skewed class-wide diagnostic trends?

3. **Interdisciplinary Subject Split & Teacher Mental Models:**
   > In many Vietnamese schools, KHTN Grade 8 is still co-taught sequentially: a Physics specialist teaches the Mechanics unit, a Chemistry specialist teaches the Chemical Change unit, and a Biology specialist teaches the Human Physiology unit. When a Biology teacher views a student profile, do they understand or trust prerequisite gap flags originating from a Physics teacher's assessment? How does the domain model handle interdisciplinary terminology mismatches?

4. **Công văn 5512 Rigid Activity Constraints:**
   > In [`024_lesson_plan_generator.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/024_lesson_plan_generator.sql#L56-L60), database constraints enforce `(setting='IN_CLASS' AND period IN (1,2)) OR (setting='OUTSIDE_CLASS' AND period IS NULL)` and limit duration to 1–45 minutes. What happens when a teacher conducts a 3-period integrated STEM double-block or an off-campus field trip? Does the rigid relational schema reject legitimate pedagogical variations?

5. **Misconception Catalog Governance:**
   > Misconceptions are represented as JSONB arrays in `question_rubrics` ([`023_student_adaptive_assessments.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/023_student_adaptive_assessments.sql#L38)). Who validates that the curated misconceptions for Vietnamese KHTN (e.g. confusing "nguyên tử" with "nguyên tố", or "khối lượng" with "trọng lượng") are pedagogically standard across regional dialects (Bắc - Trung - Nam)? What is the workflow for updating these misconceptions without invalidating historical student evaluations?

---

### Category B: Rubrics, Scoring, and Partial Credit Reality

6. **DeBERTa NLI Entailment vs. Educational Grading:**
   > The scoring engine utilizes `mDeBERTa-v3-base-mnli-xnli` fine-tuned on synthetic Vietnamese pairs ([`scoring-competitiveness-plan-20260912.md`](file:///home/ubuntu/Documents/education/docs/implementation/scoring-competitiveness-plan-20260912.md#L22)). Natural Language Inference (NLI) determines premise-hypothesis entailment, neutrality, or contradiction. Educational short-answer grading, however, requires evaluating scientific accuracy, proper units (e.g., $g/mol$ vs $g$), significant digits, and partial credit steps. How can generic NLI probabilities reliably differentiate between an answer that is *factually correct but incomplete* (half credit) versus an answer that is *fluent but scientifically wrong* (zero credit)?

7. **The Multicriterion Total Score Paradox:**
   > In `scoring-competitiveness-plan-20260912.md` item 4, a documented P1 bug shows that when an answer contains one correct criterion and one incorrect sibling criterion, the bidirectional scoring toggle causes the student to lose 100% of the credit for the valid formula. In Vietnamese school examinations, partial credit (*điểm thành phần*) is strictly awarded per step (e.g. 0.25 points for writing the formula, 0.25 points for substituting values, 0.5 points for final unit calculation). Why is the scoring model attempting holistic NLI evaluation rather than step-wise rubric decomposition?

8. **Vietnamese Mathematical & Chemical Formula Expression:**
   > Vietnamese Grade 8 students write chemical equations with diverse formatting (e.g., `2H2 + O2 -> 2H2O`, `2H₂ + O₂ \xrightarrow{t^\circ} 2H₂O`, or handwritten photos). Does the text tokenizer and lexical matcher ([`semantic_evaluator.py`](file:///home/ubuntu/Documents/education/src/khtn/domain/semantic_evaluator.py#L72)) normalize subscript numbers, superscripts, arrows, states of matter ($s, l, g, aq$), and reaction conditions ($t^\circ, xt$)? If a student writes `2H2 + O2 = 2H2O`, does the semantic evaluator penalize the equal sign?

9. **Confidence Scores & Teacher Trust Calibration:**
   > In [`worker.py`](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L186), evaluations output a `confidence_score` (currently fixed at 0.7 for hybrid or 0.6 for pure semantic). If the confidence score is a static heuristic rather than a mathematically calibrated posterior probability, how can a teacher know when an AI-suggested score actually warrants scrutiny? Will teachers simply rubber-stamp all AI scores to save time, effectively turning the "assistant" into an unmonitored automated grading engine?

---

### Category C: Teacher Workflow & Adoption Friction

10. **The Teacher Cognitive Burden Paradox:**
    > The system offers immense granularity: criterion-level scoring, misconception tags, evidence assertion revisions, pedagogical profile contexts, and lesson activity duration locking. If grading one student's 3-question quiz requires a teacher to inspect and approve 9 discrete criteria across 3 UI screens, the software will take **3x longer** than grading with a red pen on paper. Has a time-motion study been conducted with real Vietnamese public school teachers to prove that the digital workflow actually reduces workload?

11. **Gradebook Import/Export Impedance Mismatch:**
    > Vietnamese schools universally use government-contracted school information systems: **vnEdu** (VNPT) or **SMAS** (Viettel). Teachers must enter periodic marks into these portals. If our system exports rich competency claims and prerequisite diagnostics, but vnEdu/SMAS only accepts a single 0–10 floating-point score per student, how does a teacher bridge this gap without manual double-entry?

12. **Student Draft Autosave under Poor School Wi-Fi:**
    > [`student_drafts.upsert_draft`](file:///home/ubuntu/Documents/education/src/khtn/api/submissions.py#L74) executes on every draft change. In a Vietnamese computer lab where 40 students share a single 50Mbps ADSL line with high packet loss, how does the client and backend handle offline network disconnects during an in-class assessment? Will student work be silently lost if the network drops during an exam?

---

### Category D: Legal Compliance & Student Data Privacy

13. **Parental Consent Enforcement under Law 91/2025/QH15:**
    > Under Law 91/2025 and Decree 356/2025, processing personal data of middle school students (ages 11–15) requires verifiable parental consent. Where in the database schema or authentication flow is the parent/guardian entity modeled? If a parent revokes consent, how does the system execute data withdrawal ([`036_data_review_withdrawal.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/036_data_review_withdrawal.sql)) while preserving aggregate school analytics and class-wide historical curve calculations?

14. **High-Risk AI Legal Classification (Decision 33/2026/QĐ-TTg):**
    > Does the project team have a formal written legal opinion confirming whether the hybrid DeBERTa scoring engine and automated prerequisite diagnosis constitute "high-risk educational AI"? If the Ministry of Information and Communications (MIC) or MOET determines this system is high-risk, what is the contingency plan if the required algorithmic conformity assessment takes 6–12 months to obtain?

15. **Cross-Border AI Inference & Sovereign Cloud Compliance:**
    > If [`generate_external`](file:///home/ubuntu/Documents/education/src/khtn/library/provider.py#L27) routes question generation or rubric assessment to US-hosted cloud providers (e.g., OpenAI, Anthropic, Google Cloud Vertex in Singapore/US), does transmitting Vietnamese student text, questions, and curriculum context violate Decree 356/2025 cross-border data transfer regulations? Has an Impact Assessment for Cross-Border Data Transfer (*Hồ sơ đánh giá tác động chuyển dữ liệu ra nước ngoài*) been prepared?

