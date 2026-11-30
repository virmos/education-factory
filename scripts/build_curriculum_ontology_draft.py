"""Build the review-only curriculum-complete KHTN8 ontology and run protocol.

This command creates no observations and grants no training rights.  It turns
the official-scope alignment into a deterministic vocabulary and a predeclared
comparison plan that can be admitted only after subject review and rights
records are supplied.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


MISSING_DESCRIPTIONS = {
    "intro_safety": "Recognize KHTN8 tools, chemicals and safe laboratory and electrical practice.",
    "physical_chemical_changes": "Distinguish physical changes from chemical changes using observable evidence.",
    "reaction_energy": "Recognize exothermic and endothermic chemical reactions and their everyday implications.",
    "stoichiometry": "Use a balanced chemical equation to relate amounts of reactants and products.",
    "reaction_rate_catalyst": "Compare reaction speed and identify factors and catalysts that change it.",
    "archimedes": "Explain buoyancy and the conditions for floating or sinking.",
    "electricity_static_effects": "Recognize static charging and the basic thermal, light, chemical and physiological effects of current.",
    "thermal_expansion": "Explain and apply the expansion of different materials when temperature changes.",
    "homeostasis": "Interpret the idea of a stable internal environment and simple health measurements.",
    "skin_thermoregulation": "Describe skin functions and basic regulation of human body temperature.",
    "reproduction_health": "Describe human reproductive functions and age-appropriate reproductive health protection.",
    "ecology_factors": "Distinguish biotic and abiotic ecological factors and their effects on organisms.",
    "natural_balance_environment": "Explain natural balance, environmental impacts and basic protection or adaptation actions.",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: dict, *, force: bool) -> None:
    if path.exists() and not force:
        raise FileExistsError(f"Refusing to overwrite existing artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(args: argparse.Namespace) -> tuple[dict, dict]:
    alignment = json.loads(args.alignment.read_text(encoding="utf-8"))
    content = json.loads(args.content.read_text(encoding="utf-8"))
    content_by_id = {item["id"]: item for item in content["concepts"]}
    by_unit: dict[str, list[dict]] = {}
    for item in alignment["catalog"]["concepts"]:
        if item["official_unit_id"]:
            by_unit.setdefault(item["official_unit_id"], []).append(item)

    concepts = []
    for unit in alignment["official_units"]:
        unit_id = unit["id"]
        existing = by_unit.get(unit_id, [])
        if existing:
            for item in existing:
                old = content_by_id[item["concept_id"]]
                concepts.append({
                    "id": item["concept_id"],
                    "official_unit_id": unit_id,
                    "title": old["title"],
                    "description": old["description"],
                    "official_printed_pages": unit["pages"],
                    "label_role": "legacy_catalog_label",
                    "current_fit": item["objective_fit"],
                    "training_eligible": False,
                    "review_status": "PENDING_SUBJECT_REVIEW",
                    "review_requirements": [
                        "one curriculum reviewer for train/dev wording",
                        "two independent reviewers for sealed test/challenge wording",
                        "adjudication for disagreement",
                    ],
                })
        else:
            if unit_id not in MISSING_DESCRIPTIONS:
                raise ValueError(f"Missing draft description for official unit: {unit_id}")
            concepts.append({
                "id": f"khtn8_{unit_id}",
                "official_unit_id": unit_id,
                "title": unit["title"],
                "description": MISSING_DESCRIPTIONS[unit_id],
                "official_printed_pages": unit["pages"],
                "label_role": "new_curriculum_candidate",
                "current_fit": "missing",
                "training_eligible": False,
                "review_status": "PENDING_SUBJECT_REVIEW",
                "review_requirements": [
                    "one curriculum reviewer for train/dev wording",
                    "two independent reviewers for sealed test/challenge wording",
                    "adjudication for disagreement",
                ],
            })

    legacy_ids = [item["id"] for item in concepts if item["label_role"] == "legacy_catalog_label"]
    new_ids = [item["id"] for item in concepts if item["label_role"] == "new_curriculum_candidate"]
    shared_units = [
        {"official_unit_id": unit_id, "legacy_ids": [item["concept_id"] for item in items]}
        for unit_id, items in by_unit.items() if len(items) > 1
    ]
    ontology = {
        "schema_version": 1,
        "id": "khtn8-curriculum-ontology-v2-draft-20260906",
        "status": "DRAFT_PENDING_SUBJECT_REVIEW",
        "purpose": "Curriculum-complete candidate vocabulary for the next retrieval benchmark; not a published curriculum or training authorization.",
        "curriculum_reference": {
            "alignment_report": str(args.alignment),
            "pdf_sha256": alignment["source"]["pdf_sha256"],
            "training_eligible": False,
        },
        "supersedes_content_id": content["id"],
        "official_unit_count": len(alignment["official_units"]),
        "label_count": len(concepts),
        "concepts": concepts,
        "migration": {
            "existing_30_label_concepts_preserved": len(legacy_ids),
            "new_label_count": len(new_ids),
            "legacy_multi_label_units": shared_units,
            "merge_review_required": True,
            "rename_policy": "Do not silently merge labels; retain all legacy IDs as aliases until teacher review approves the v2 vocabulary.",
        },
        "rights_and_review": {
            "rights_status": "No observation rights granted by this ontology",
            "reviewers_registered": 0,
            "promotion_allowed": False,
        },
        "limitations": [
            "Descriptions are engineering paraphrases for review, not copied curriculum text.",
            "No observation rows, learner records or evaluation labels are included.",
            "Do not train or evaluate a release checkpoint against this draft until subject review and rights records exist.",
        ],
    }
    protocol = {
        "schema_version": 1,
        "id": "khtn8-next-training-protocol-v1-20260906",
        "status": "READY_FOR_REVIEWED_DATA_NOT_EXECUTABLE_YET",
        "created_at_utc": "2026-09-06T00:00:00+00:00",
        "objective": "Compare retrieval strategies on a curriculum-complete, independently reviewed Vietnamese Grade 8 KHTN observation task and select a checkpoint for teacher pilot only if every safety and evidence gate passes.",
        "inputs": {
            "ontology": str(args.output),
            "ontology_sha256": digest(args.output) if args.output.exists() else None,
            "curriculum_alignment": str(args.alignment),
            "current_acceptance": "ml/local_acceptance_v1.json",
        },
        "vocabulary": {
            "official_unit_count": len(alignment["official_units"]),
            "candidate_label_count": len(concepts),
            "legacy_label_count": len(legacy_ids),
            "new_label_count": len(new_ids),
            "legacy_multi_label_units": shared_units,
        },
        "admission_gates": [
            "Every observation has an authorized rights record covering model training and evaluation.",
            "Train/dev wording has one active curriculum reviewer; sealed test/challenge have two independent reviewers and adjudication.",
            "No child identity, health, family, discipline, rank or personality label is collected for this task.",
            "Author, source, scenario and paraphrase families are disjoint across train/dev/sealed test/challenge.",
            "No generated observation is admitted to sealed test or challenge; synthetic rows are train/dev diagnostics only.",
            "The sealed custodian withholds labels from training, tuning and model selection.",
        ],
        "required_splits": {
            "train": {"origin": "authentic or authorized source-derived", "minimum_observations": 600, "role": "fit encoder or train contrastive adapter"},
            "dev": {"origin": "authentic or authorized source-derived", "minimum_observations": 200, "role": "select checkpoint, temperature/policy and threshold"},
            "sealed_test": {"origin": "independently reviewed authentic or authorized source-derived", "minimum_in_scope": 300, "minimum_oos": 200, "role": "single confirmatory evaluation; labels withheld"},
            "challenge": {"origin": "prospective human-authored, independently reviewed", "minimum_observations": 100, "role": "post-freeze unseen robustness; never tune on it"},
        },
        "candidates": [
            {"id": "bm25", "kind": "lexical_control", "training": "none", "status": "required_control"},
            {"id": "frozen_e5", "kind": "dense_retrieval", "training": "none", "status": "required_control"},
            {"id": "e5_wikimedia_prototypes", "kind": "dense_retrieval_catalog_enrichment", "training": "none", "status": "selected_experimental_baseline_only_after_source_review"},
            {"id": "e5_supervised_contrastive", "kind": "dual_encoder_adaptation", "training": "last_two_layers; multi-positive InfoNCE; no-match ceiling", "status": "challenger"},
            {"id": "bm25_e5_rrf", "kind": "rank_fusion_control", "training": "none", "status": "required_control"},
            {"id": "aiteamvn_vietnamese_embedding", "kind": "Vietnamese_dense_retrieval", "training": "frozen Apache-2.0 Vietnamese embedding; tokenizer contract must be recorded", "status": "diagnostic_challenger_pending_rights_review"},
            {"id": "bm25_aiteamvn_rrf", "kind": "rank_fusion_control", "training": "none", "status": "required_challenger_on_reviewed_data"},
            {"id": "e5_full_catalog_or_hard_negative", "kind": "ablation", "training": "only if a predeclared hypothesis survives clean dev", "status": "optional_last"},
        ],
        "policy_and_calibration": {
            "selection_data": "dev only",
            "required_calibration": "Fit score/margin and split-conformal prediction-set thresholds only on a disjoint dev calibration slice; never call raw cosine a probability.",
            "abstention": "Independent scope gate plus score/top1-top2 margin for singleton suggestions; use a split-conformal set for coverage, and abstain to clarification when the set is empty or larger than three.",
            "conformal": {
                "method": "n-plus-one order statistic on negative max-positive score with an independent OOS upper quantile",
                "target_coverage": 0.90,
                "max_set_size": 3,
                "max_oos_false_suggestion_rate": 0.05,
                "report": ["full_set_coverage", "bounded_set_coverage", "bounded_coverage", "oos_false_suggestion", "singleton_accuracy"],
                "source": "scripts/evaluate_conformal_policy_dev.py",
            },
            "future_upgrade": "Evaluate the conformal set policy on a sealed, family-disjoint test without tuning its threshold; preserve full-set coverage separately from bounded teacher-facing coverage.",
        },
        "metrics": {
            "primary": ["selective_top1_at_matched_coverage", "oos_false_suggestion_rate", "raw_top3"],
            "secondary": ["coverage", "selective_top3", "MRR", "NDCG3", "per_unit_recall", "ambiguous_slice", "short_text_slice"],
            "uncertainty": "Wilson intervals plus paired bootstrap with identical emitted coverage; preserve raw and selective denominators.",
        },
        "promotion_gates": {
            "data": "All admission gates pass.",
            "model": "raw_top3>=0.90, selective_top1>=0.85, coverage>=0.70, OOS<=0.05",
            "advantage": ">=5 percentage-point selective top1 improvement over strongest baseline with paired 95% CI lower bound >0 at matched coverage",
            "downstream": "entailed_claim>=0.95, aligned_diagnostic_practice>=0.90, answer_key_correct>=0.95, clarification_abstention>=0.90, critical_errors=0",
            "operations": "Reload parity, latency on target teacher hardware, deployed checkpoint hash and manual fallback verified.",
        },
        "execution_order": [
            "Review ontology and rights register",
            "Collect and adjudicate observations",
            "Freeze family-disjoint manifests",
            "Train only on train/dev",
            "Select policy on dev",
            "Seal and evaluate once",
            "Run prospective challenge after checkpoint freeze",
            "Run teacher workflow and time-saving study",
            "Promote only if all gates pass",
        ],
        "blocked_until": [
            "Authorized reviewed data exists for the 13 missing units",
            "Sealed test custodian and reviewers are assigned",
            "Teacher workflow acceptance evidence exists",
        ],
    }
    # The protocol needs the final ontology digest, so build it once first.
    ontology_bytes = json.dumps(ontology, ensure_ascii=False, indent=2) + "\n"
    protocol["inputs"]["ontology_sha256"] = hashlib.sha256(ontology_bytes.encode("utf-8")).hexdigest()
    return ontology, protocol


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alignment", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol-output", type=Path, required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    ontology, protocol = build(args)
    write_json(args.output, ontology, force=args.force)
    write_json(args.protocol_output, protocol, force=args.force)
    print(json.dumps({
        "ontology": str(args.output),
        "protocol": str(args.protocol_output),
        "official_units": ontology["official_unit_count"],
        "candidate_labels": ontology["label_count"],
        "new_labels": ontology["migration"]["new_label_count"],
        "status": protocol["status"],
    }, ensure_ascii=False))
