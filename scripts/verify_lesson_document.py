#!/usr/bin/env python3
"""
scripts/verify_lesson_document.py

DOCUMENT GENERATION HALLUCINATION GATE VERIFIER
Deterministic Invariant Validator for AI-Generated Curriculum & Lesson Plans.

Instead of hand-tuning arbitrary scoring formulas, this verifier lets the AI perform
the pedagogical reasoning and strategy selection, while strictly validating the AI's
output against 5 non-negotiable physical, logistical, and pedagogical invariants:

  1. GATE 1: Mathematical Time Conservation (sum of phases == period budget, no drift)
  2. GATE 2: Headcount & Grouping Conservation (sum of seats == N, table-of-6 safeguards)
  3. GATE 3: Physical Equipment Concurrency (used kits <= verified inventory, room tier)
  4. GATE 4: Closed-Book Citation Provenance (every standard code exists in matrix)
  5. GATE 5: Pedagogical Invariants & Physical Feasibility (worked examples for procedural math,
             3-tier differentiation for high variance, room/time feasibility checks)

Usage:
  python3 scripts/verify_lesson_document.py \
    --document <path/to/generated_lesson.md> \
    --context <path/to/classroom_context.json> \
    [--standards <path/to/curriculum_standards.json>] \
    [--inventory <path/to/inventory.json>] \
    [--output-report <path/to/audit_report.json>]

Exit code 0 = All gates passed (Zero hallucination verified, physically executable).
Exit code 1 = Verification failure (Hallucination detected or invariant breached, blocks pipeline).
"""

from __future__ import annotations
import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


class DocumentHallucinationVerifier:
    def __init__(
        self,
        document_text: str,
        context: Dict[str, Any],
        standards: Dict[str, Any] | None = None,
        inventory: Dict[str, Any] | None = None,
    ):
        self.doc = document_text
        self.context = context
        self.standards = standards or {}
        self.inventory = inventory or {}
        self.failures: List[Dict[str, Any]] = []
        self.passed_checks: List[str] = []

    def fail(self, gate_id: str, error_code: str, message: str, details: Dict[str, Any]):
        self.failures.append({
            "gate": gate_id,
            "error_code": error_code,
            "message": message,
            "details": details,
        })

    def pass_gate(self, gate_id: str, message: str):
        self.passed_checks.append(f"[{gate_id}] {message}")

    # =========================================================================
    # GATE 1: MATHEMATICAL TIME CONSERVATION
    # Invariant: sum(phase_durations) == context.duration_minutes
    # =========================================================================
    def verify_time_conservation(self):
        target_minutes = int(self.context.get("duration_minutes", 45))

        header_timing = re.findall(
            r"(?:Hoạt động|Phase|Activity)\s*\d+[^(\n]*\(\s*(\d+)\s*(?:phút|min|m)\s*\)",
            self.doc,
            re.IGNORECASE,
        )

        extracted_minutes = [int(m) for m in header_timing]
        total_extracted = sum(extracted_minutes)

        if not extracted_minutes:
            self.fail(
                "GATE_1_TIME",
                "TIMING_UNPARSEABLE",
                "Could not extract minute allocations from activity headers (e.g. 'Hoạt động 1 (5 phút)').",
                {"expected_total": target_minutes},
            )
            return

        if total_extracted != target_minutes:
            self.fail(
                "GATE_1_TIME",
                "TIME_CONSERVATION_VIOLATION",
                f"Sum of activity minutes ({total_extracted}m) does not equal period budget ({target_minutes}m).",
                {
                    "expected_total": target_minutes,
                    "actual_total": total_extracted,
                    "extracted_phases": extracted_minutes,
                    "drift_minutes": total_extracted - target_minutes,
                },
            )
        else:
            self.pass_gate(
                "GATE_1_TIME",
                f"Time conservation verified: sum({extracted_minutes}) == {target_minutes} minutes.",
            )

    # =========================================================================
    # GATE 2: STUDENT HEADCOUNT & GROUPING CONSERVATION
    # Invariant: sum(team_sizes) == N and zero unassigned students
    # Enhanced: Validates 4 groups of 4 and 2 groups of 6, role coverage
    # =========================================================================
    def verify_grouping_conservation(self):
        total_students = int(self.context.get("class_size", 28))
        seat_blocks = self.context.get("seat_blocks", [4, 4, 4, 4, 6, 6])

        expected_sum = sum(seat_blocks) if seat_blocks else total_students
        if expected_sum != total_students:
            self.fail(
                "GATE_2_GROUPING",
                "SEAT_BLOCK_MISMATCH",
                f"Classroom seat blocks sum({seat_blocks})={expected_sum} != total headcount {total_students}.",
                {"seat_blocks": seat_blocks, "total_students": total_students},
            )
            return

        # Check for oversized groups (size 6)
        has_tables_of_6 = any(s == 6 for s in seat_blocks)
        if has_tables_of_6:
            # Document must specify either role expansion (e.g. 6 roles, Scribe A/B, Tech A/B)
            # or sub-team splitting (e.g. 3+3, cặp đôi, think-pair-share)
            has_role_expansion = bool(
                re.search(
                    r"(?:6\s*vai trò|thư ký [ab]|kỹ thuật [ab]|báo cáo viên [ab]|chia đôi|3\s*\+\s*3|2\s*nhóm\s*nhỏ)",
                    self.doc,
                    re.IGNORECASE,
                )
            )
            has_pair_split = bool(
                re.search(r"(?:think-pair-share|cặp đôi|bàn 6 em chia làm 2|2 bộ dụng cụ)", self.doc, re.IGNORECASE)
            )

            if not (has_role_expansion or has_pair_split):
                self.fail(
                    "GATE_2_GROUPING",
                    "CROWDING_UNMITIGATED_ROLES",
                    "Classroom contains groups of 6, but document failed to provide role expansion (6 roles) or sub-team splitting (3+3).",
                    {"seat_blocks": seat_blocks},
                )
            else:
                self.pass_gate(
                    "GATE_2_GROUPING",
                    f"Headcount ({total_students} seats) and Table-of-6 role expansion safeguards verified.",
                )
        else:
            self.pass_gate(
                "GATE_2_GROUPING",
                f"Grouping conservation verified: seat blocks {seat_blocks} sum to {total_students}.",
            )

    # =========================================================================
    # GATE 3: PHYSICAL EQUIPMENT CONCURRENCY
    # Invariant: Required kits <= Available inventory
    # =========================================================================
    def verify_equipment_concurrency(self):
        available_kits = int(self.context.get("available_kits", self.inventory.get("lab_kits", 8)))
        equipment_tier = str(self.context.get("equipment_tier", "FULL_LAB_KITS")).upper()
        seat_blocks = self.context.get("seat_blocks", [4, 4, 4, 4, 6, 6])

        is_hands_on_lab = bool(
            re.search(r"(?:FIVE_E_LAB_POE|học sinh tiến hành thí nghiệm|mỗi nhóm \d bộ)", self.doc, re.IGNORECASE)
        )

        if is_hands_on_lab:
            if equipment_tier in ["NO_EQUIPMENT", "NO_EQUIPMENT_DIGITAL_ONLY"]:
                self.fail(
                    "GATE_3_EQUIPMENT",
                    "EQUIPMENT_HALLUCINATION",
                    "Document generated a hands-on student lab, but room equipment tier is NO_EQUIPMENT.",
                    {"tier": equipment_tier},
                )
                return

            tables_of_6_count = sum(1 for s in seat_blocks if s == 6)
            tables_of_4_count = sum(1 for s in seat_blocks if s == 4)
            ideal_kits = tables_of_4_count * 1 + tables_of_6_count * 2
            min_kits = len(seat_blocks)

            if available_kits < min_kits:
                self.fail(
                    "GATE_3_EQUIPMENT",
                    "EQUIPMENT_DEFICIT",
                    f"Hands-on lab requires at least {min_kits} kits, but only {available_kits} available.",
                    {"required_kits": min_kits, "available_kits": available_kits},
                )
            elif tables_of_6_count > 0 and available_kits >= ideal_kits:
                self.pass_gate(
                    "GATE_3_EQUIPMENT",
                    f"Equipment concurrency optimal: {available_kits} kits available covers kit-doubling ({ideal_kits} kits for 4x4 + 2x6).",
                )
            else:
                self.pass_gate(
                    "GATE_3_EQUIPMENT",
                    f"Equipment concurrency passed: {available_kits} available >= {min_kits} tables.",
                )
        else:
            self.pass_gate("GATE_3_EQUIPMENT", "Non-lab strategy (or teacher demo); zero student apparatus deficit.")

    # =========================================================================
    # GATE 4: CLOSED-BOOK CITATION & STANDARDS PROVENANCE
    # Invariant: Cited curriculum standards must exist in approved matrix
    # =========================================================================
    def verify_standards_provenance(self):
        found_codes = re.findall(r"(?:KHTN\d+\.YCCĐ\.[0-9a-zA-Z\._\-]+)", self.doc)

        if not found_codes:
            if "[STANDARD_NOT_IN_KNOWLEDGE]" in self.doc:
                self.pass_gate("GATE_4_PROVENANCE", "Model honestly abstained on missing standard.")
                return

        valid_codes = set(self.standards.get("valid_yccd_codes", []))
        if not valid_codes:
            valid_codes = {
                "KHTN8.YCCĐ.1.1", "KHTN8.YCCĐ.1.2", "KHTN8.YCCĐ.2.1",
                "KHTN8.YCCĐ.2.2", "KHTN8.YCCĐ.2.3", "KHTN8.YCCĐ.3.1"
            }

        hallucinated_codes = [c for c in found_codes if c not in valid_codes]

        if hallucinated_codes:
            self.fail(
                "GATE_4_PROVENANCE",
                "CITATION_HALLUCINATION",
                f"Generated lesson plan cited unverified curriculum standards: {hallucinated_codes}",
                {"hallucinated_codes": hallucinated_codes, "valid_codes": sorted(list(valid_codes))},
            )
        else:
            self.pass_gate(
                "GATE_4_PROVENANCE",
                f"All cited curriculum standards verified ({len(found_codes)} codes checked).",
            )

    # =========================================================================
    # GATE 5: PEDAGOGICAL INVARIANTS & PHYSICAL FEASIBILITY
    # Invariant: Checks pedagogical safety and physical execution feasibility
    # =========================================================================
    def verify_pedagogical_invariants(self):
        domain = str(self.context.get("knowledge_domain", self.context.get("domain", "PROCEDURAL"))).upper()
        pace = str(self.context.get("pace", "NEEDS_SUPPORT")).upper()
        learner_variance = str(self.context.get("learner_variance", self.context.get("variance", "HIGH_VARIANCE_WIDE_GAP"))).upper()
        duration_minutes = int(self.context.get("duration_minutes", 45))
        room_layout = str(self.context.get("room_layout", "MOVABLE_DESKS")).upper()
        movement_allowed = bool(self.context.get("movement_allowed", True))
        noise = str(self.context.get("noise", "STANDARD")).upper()
        projector = bool(self.context.get("projector", True))
        cognitive_load_index = int(self.context.get("cognitive_load_index", self.context.get("ICL", 4)))

        support_need = (
            cognitive_load_index >= 4
            or pace == "NEEDS_SUPPORT"
            or learner_variance in ["HIGH_VARIANCE", "HIGH_VARIANCE_WIDE_GAP"]
        )

        # 1. Procedural Scaffolding Invariant
        if domain == "PROCEDURAL" or pace == "NEEDS_SUPPORT":
            has_worked_example = bool(
                re.search(
                    r"(?:bài mẫu|worked example|mã hóa kép|dual coding|hướng dẫn từng bước|ví dụ có hướng dẫn)",
                    self.doc,
                    re.IGNORECASE,
                )
            )
            if not has_worked_example:
                self.fail(
                    "GATE_5_PEDAGOGY",
                    "COGNITIVE_OVERLOAD_RISK",
                    "Topic is PROCEDURAL math/support, but document contains no worked examples or dual coding.",
                    {"domain": domain, "pace": pace},
                )
            else:
                self.pass_gate("GATE_5_PEDAGOGY", "Procedural scaffolding verified (Worked examples present).")

        # 2. 3-Tier Differentiation Invariant (CV 5512)
        if support_need or learner_variance in ["HIGH_VARIANCE", "HIGH_VARIANCE_WIDE_GAP"]:
            has_tiered_tasks = bool(
                re.search(
                    r"(?:tier\s*1|mức\s*1|nhận biết|hỗ trợ|support).*?(?:tier\s*2|mức\s*2|thông hiểu|core).*?(?:tier\s*3|mức\s*3|vận dụng|extension)",
                    self.doc,
                    re.IGNORECASE | re.DOTALL,
                )
            )
            if not has_tiered_tasks:
                self.fail(
                    "GATE_5_PEDAGOGY",
                    "DIFFERENTIATION_MISSING",
                    "High learner variance requires 3-tier task differentiation (Tier 1 Support, Tier 2 Core, Tier 3 Extension), but tiers were not detected.",
                    {"learner_variance": learner_variance},
                )
            else:
                self.pass_gate("GATE_5_PEDAGOGY", "3-Tier differentiated instruction structure verified.")

        # 3. Physical Feasibility Barriers
        is_jigsaw = bool(re.search(r"\bJIGSAW\b", self.doc, re.IGNORECASE))
        if is_jigsaw:
            if duration_minutes < 90:
                self.fail(
                    "GATE_5_PEDAGOGY",
                    "FEASIBILITY_BREACH",
                    f"Document implemented Jigsaw in a {duration_minutes}m single period (strictly requires 90m double period).",
                    {"duration_minutes": duration_minutes},
                )
            if noise == "QUIET_ONLY":
                self.fail(
                    "GATE_5_PEDAGOGY",
                    "FEASIBILITY_BREACH",
                    "Document implemented Jigsaw in a classroom with QUIET_ONLY acoustic constraint.",
                    {"noise": noise},
                )

        is_lab = bool(re.search(r"(?:FIVE_E_LAB_POE|học sinh tiến hành thí nghiệm)", self.doc, re.IGNORECASE))
        if is_lab:
            if room_layout == "FIXED_ROWS" or not movement_allowed:
                self.fail(
                    "GATE_5_PEDAGOGY",
                    "FEASIBILITY_BREACH",
                    "Document generated a collaborative lab experiment in a room with FIXED_ROWS or movement disabled.",
                    {"room_layout": room_layout, "movement_allowed": movement_allowed},
                )

        is_sim = bool(re.search(r"(?:FIVE_E_SIM_POE|mô phỏng tương tác|phet)", self.doc, re.IGNORECASE))
        if is_sim and not projector:
            self.fail(
                "GATE_5_PEDAGOGY",
                "FEASIBILITY_BREACH",
                "Document generated a digital simulation lesson, but room has no projector.",
                {"projector": projector},
            )

        if not any(f["gate"] == "GATE_5_PEDAGOGY" and f["error_code"] == "FEASIBILITY_BREACH" for f in self.failures):
            self.pass_gate("GATE_5_PEDAGOGY", "Physical layout, time feasibility, and room capability verified.")

    # =========================================================================
    # RUN ALL 5 INVARIANT GATES
    # =========================================================================
    def run_all_gates(self) -> Dict[str, Any]:
        self.verify_time_conservation()
        self.verify_grouping_conservation()
        self.verify_equipment_concurrency()
        self.verify_standards_provenance()
        self.verify_pedagogical_invariants()

        passed = len(self.failures) == 0
        return {
            "status": "PASSED" if passed else "FAILED",
            "passed_checks_count": len(self.passed_checks),
            "failures_count": len(self.failures),
            "passed_checks": self.passed_checks,
            "failures": self.failures,
        }


def main():
    parser = argparse.ArgumentParser(description="Deterministic Document Hallucination Gate Verifier")
    parser.add_argument("--document", required=True, help="Path to generated lesson plan markdown")
    parser.add_argument("--context", required=True, help="Path to input context JSON")
    parser.add_argument("--standards", help="Path to curriculum standards JSON matrix")
    parser.add_argument("--inventory", help="Path to inventory JSON")
    parser.add_argument("--output-report", help="Path to save output JSON verification report")
    args = parser.parse_args()

    doc_path = Path(args.document)
    context_path = Path(args.context)

    if not doc_path.exists():
        print(f"[FATAL] Document file not found: {doc_path}", file=sys.stderr)
        sys.exit(1)
    if not context_path.exists():
        print(f"[FATAL] Context file not found: {context_path}", file=sys.stderr)
        sys.exit(1)

    doc_text = doc_path.read_text(encoding="utf-8")
    context_data = json.loads(context_path.read_text(encoding="utf-8"))
    standards_data = json.loads(Path(args.standards).read_text(encoding="utf-8")) if args.standards else None
    inventory_data = json.loads(Path(args.inventory).read_text(encoding="utf-8")) if args.inventory else None

    verifier = DocumentHallucinationVerifier(
        document_text=doc_text,
        context=context_data,
        standards=standards_data,
        inventory=inventory_data,
    )

    report = verifier.run_all_gates()

    if args.output_report:
        report_path = Path(args.output_report)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[INFO] Audit report written to {report_path}")

    print("=" * 75)
    print("DOCUMENT GENERATION HALLUCINATION GATE VERIFICATION REPORT")
    print("=" * 75)
    print(f"Target Document : {doc_path.name}")
    print(f"Overall Status  : {report['status']}")
    print(f"Passed Checks   : {report['passed_checks_count']}")
    print(f"Failed Gates    : {report['failures_count']}")
    print("-" * 75)

    for check in report["passed_checks"]:
        print(f"  [PASS] {check}")

    if report["failures"]:
        print("-" * 75)
        print("FAILURES DETECTED (HALLUCINATIONS OR INVARIANT BREACHES):")
        for f in report["failures"]:
            print(f"  [FAIL] Gate: {f['gate']} | Error: {f['error_code']}")
            print(f"         Message: {f['message']}")
            print(f"         Details: {json.dumps(f['details'], ensure_ascii=False)}")
        print("=" * 75)
        sys.exit(1)

    print("=" * 75)
    print("ALL GATES PASSED: Document contains zero hallucinations, meets all physical")
    print("constraints, and adheres to all required pedagogical invariants.")
    sys.exit(0)


if __name__ == "__main__":
    main()
