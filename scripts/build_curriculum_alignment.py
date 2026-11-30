"""Build a rights-aware Grade 8 KHTN curriculum alignment audit.

The curriculum PDF is treated as a reference authority only.  This command
records the downloaded artifact, extracts a stable hash, and compares the
current retrieval catalog with the Grade 8 units before another model run is
considered.  It deliberately does not copy curriculum prose into training
examples or grant a reuse license.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


OFFICIAL_UNITS = [
    {"id": "intro_safety", "title": "Mở đầu: dụng cụ, hoá chất và an toàn", "pages": [43]},
    {"id": "physical_chemical_changes", "title": "Biến đổi vật lí và hoá học", "pages": [43]},
    {"id": "chemical_reaction", "title": "Phản ứng hoá học", "pages": [43]},
    {"id": "reaction_energy", "title": "Năng lượng trong phản ứng hoá học", "pages": [43]},
    {"id": "conservation_mass", "title": "Định luật bảo toàn khối lượng", "pages": [43]},
    {"id": "chemical_equation", "title": "Phương trình hoá học", "pages": [43, 44]},
    {"id": "mol_gas_density", "title": "Mol và tỉ khối chất khí", "pages": [44]},
    {"id": "stoichiometry", "title": "Tính theo phương trình hoá học", "pages": [44]},
    {"id": "solution_concentration", "title": "Nồng độ dung dịch", "pages": [44]},
    {"id": "reaction_rate_catalyst", "title": "Tốc độ phản ứng và chất xúc tác", "pages": [44, 45]},
    {"id": "acid", "title": "Acid", "pages": [45]},
    {"id": "base", "title": "Base", "pages": [45]},
    {"id": "ph", "title": "Thang đo pH", "pages": [45, 46]},
    {"id": "oxide", "title": "Oxide", "pages": [46]},
    {"id": "salt", "title": "Muối", "pages": [46]},
    {"id": "fertilizer", "title": "Phân bón hoá học", "pages": [46, 47]},
    {"id": "density", "title": "Khối lượng riêng", "pages": [47]},
    {"id": "archimedes", "title": "Lực đẩy Archimedes và vật nổi", "pages": [47]},
    {"id": "pressure", "title": "Áp suất trên bề mặt", "pages": [47]},
    {"id": "liquid_gas_pressure", "title": "Áp suất chất lỏng và chất khí", "pages": [47, 48]},
    {"id": "force_moment_lever", "title": "Tác dụng làm quay, đòn bẩy và moment lực", "pages": [48]},
    {"id": "electricity_static_effects", "title": "Nhiễm điện và tác dụng của dòng điện", "pages": [48]},
    {"id": "current_source", "title": "Dòng điện và nguồn điện", "pages": [48]},
    {"id": "circuit_measurement", "title": "Mạch điện và đo cường độ, hiệu điện thế", "pages": [48, 49]},
    {"id": "heat_energy_internal", "title": "Năng lượng nhiệt và nội năng", "pages": [49]},
    {"id": "thermal_transfer", "title": "Dẫn nhiệt, đối lưu và bức xạ nhiệt", "pages": [49]},
    {"id": "thermal_expansion", "title": "Sự nở vì nhiệt", "pages": [49]},
    {"id": "body_organization", "title": "Khái quát về cơ thể người", "pages": [50]},
    {"id": "locomotor", "title": "Hệ vận động ở người", "pages": [50]},
    {"id": "digestive", "title": "Dinh dưỡng và tiêu hoá", "pages": [50, 51, 52]},
    {"id": "circulatory_immunity", "title": "Máu, tuần hoàn và miễn dịch", "pages": [52, 53]},
    {"id": "respiratory", "title": "Hệ hô hấp", "pages": [53, 54]},
    {"id": "excretory", "title": "Hệ bài tiết", "pages": [54]},
    {"id": "homeostasis", "title": "Điều hoà môi trường trong", "pages": [54]},
    {"id": "nervous_senses", "title": "Hệ thần kinh và các giác quan", "pages": [55]},
    {"id": "endocrine", "title": "Hệ nội tiết", "pages": [56]},
    {"id": "skin_thermoregulation", "title": "Da và điều hoà thân nhiệt", "pages": [56]},
    {"id": "reproduction_health", "title": "Sinh sản và sức khoẻ sinh sản", "pages": [57]},
    {"id": "ecology_factors", "title": "Môi trường và nhân tố sinh thái", "pages": [57]},
    {"id": "ecosystem_biodiversity", "title": "Quần thể, quần xã, hệ sinh thái và đa dạng", "pages": [57, 58]},
    {"id": "natural_balance_environment", "title": "Cân bằng tự nhiên và bảo vệ môi trường", "pages": [58, 59]},
]


CATALOG_ALIGNMENT = {
    "chemical_reaction": ("chemical_reaction", "partial", "The catalog covers reactions but omits the explicit physical-versus-chemical distinction and experiment objective."),
    "conservation_mass": ("conservation_mass", "partial", "The principle is present; the curriculum also requires an evidence-producing experiment."),
    "chemical_equation": ("chemical_equation", "partial", "Equation reading is present; the curriculum also requires writing and interpreting equations."),
    "mol": ("mol_gas_density", "partial", "Mol is present, but gas density, standard molar volume and stoichiometric use are separate requirements."),
    "solution": ("solution_concentration", "partial", "Qualitative solution recognition is present; concentration and preparation are not represented."),
    "acid": ("acid", "partial", "The topic is present, but experimental observations and common applications are not encoded."),
    "base": ("base", "partial", "The topic is present, but hydroxide solubility and experimental evidence are not encoded."),
    "ph": ("ph", "partial", "The scale is present, but measurement and real context requirements are not encoded."),
    "oxide": ("oxide", "partial", "The topic is present, but formation, classification and experiment objectives are not encoded."),
    "salt": ("salt", "partial", "The topic is present, but solubility, preparation and reaction families are not encoded."),
    "fertilizer": ("fertilizer", "partial", "The role is present, but composition, environmental impact and mitigation are not encoded."),
    "density": ("density", "partial", "The formula is present, but the curriculum requires measurement across object types."),
    "pressure": ("pressure", "partial", "Surface pressure is present, but applications and atmospheric-pressure evidence are separate."),
    "liquid_pressure": ("liquid_gas_pressure", "partial", "Liquid pressure is present; gas pressure and transmission are not represented."),
    "force_moment": ("force_moment_lever", "partial", "Moment is present, but lever types and practical use are not represented."),
    "current": ("current_source", "partial", "Current is present, but static charge, sources and current effects are separate requirements."),
    "circuit": ("circuit_measurement", "partial", "Circuit reading is present, but construction, symbols and measurement procedures are not represented."),
    "voltage": ("circuit_measurement", "partial", "Voltage is present, but measurement procedure and units are not represented."),
    "heat_energy": ("heat_energy_internal", "partial", "Heat energy is present, but internal-energy measurement is not represented."),
    "heat_exchange": ("thermal_transfer", "partial", "Heat transfer direction is present, but conduction, convection, radiation and expansion are separate."),
    "body_organization": ("body_organization", "partial", "The catalog covers levels of organization, while the official unit asks for organ and system roles."),
    "locomotor": ("locomotor", "partial", "The topic is present, but health, lever linkage and practical first-aid objectives are not represented."),
    "digestive": ("digestive", "partial", "The pathway is present, but nutrition, food safety and practical investigation are not represented."),
    "respiratory": ("respiratory", "partial", "The topic is present, but health, pollution and first-aid objectives are not represented."),
    "circulatory": ("circulatory_immunity", "partial", "Circulation is present, but blood components, immunity and measurement are not represented."),
    "excretory": ("excretory", "partial", "The system is present, but the official topic also requires organ structure and health investigation."),
    "nervous": ("nervous_senses", "partial", "The nervous system is present, but sensory organs and health objectives are not represented."),
    "endocrine": ("endocrine", "partial", "The topic is present, but disease prevention and practical health objectives are not represented."),
    "ecosystem": ("ecosystem_biodiversity", "partial", "Ecosystem is present, but population/community structure and field investigation are not represented."),
    "biodiversity": ("ecosystem_biodiversity", "partial", "Biodiversity is present, but the official scope also requires food webs, biosphere and protection."),
}

EVIDENCE_TERMS = {
    "mol": ["Mol và tỉ khối"],
    "liquid_pressure": ["Áp suất trên một bề mặt", "Áp suất trong chất lỏng"],
    "force_moment": ["Tác dụng làm quay"],
    "heat_energy": ["Năng lượng nhiệt"],
    "heat_exchange": ["Dẫn nhiệt, đối lưu", "truyền năng lượng"],
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pdf_page_count(path: Path) -> int | None:
    matches = [int(value) for value in re.findall(rb"/Count\s+(\d+)", path.read_bytes())]
    return max(matches) if matches else None


def first_line(text: str, terms: list[str], *, start: int = 1, end: int | None = None) -> int | None:
    for index, line in enumerate(text.splitlines(), start=1):
        if index < start or (end is not None and index > end):
            continue
        if any(term.casefold() in line.casefold() for term in terms):
            return index
    return None


def build(args: argparse.Namespace) -> dict:
    pdf = args.pdf
    extracted = args.extracted_text
    content = json.loads(args.content.read_text(encoding="utf-8"))
    source_text = extracted.read_text(encoding="utf-8")
    text_lines = source_text.splitlines()
    grade8_markers = [
        index for index, line in enumerate(text_lines, start=1)
        if line.strip() == "LỚP 8"
    ]
    grade9_markers = [
        index for index, line in enumerate(text_lines, start=1)
        if line.strip() == "LỚP 9"
    ]
    grade8_start = grade8_markers[-1] if grade8_markers else 1
    grade8_end = next((index - 1 for index in grade9_markers if index > grade8_start), len(text_lines))
    concepts = {item["id"]: item for item in content["concepts"]}
    content_hash = sha256(args.content)
    pdf_hash = sha256(pdf)
    text_hash = sha256(extracted)
    retrieved = args.retrieved_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    alignment = []
    mapped_units = set()
    for concept_id, concept in concepts.items():
        unit_id, status, limitation = CATALOG_ALIGNMENT.get(
            concept_id, (None, "unmapped", "No explicit Grade 8 unit mapping was authored."))
        unit = next((item for item in OFFICIAL_UNITS if item["id"] == unit_id), None)
        if unit:
            mapped_units.add(unit_id)
        terms = EVIDENCE_TERMS.get(concept_id, [concept.get("title", "")])
        if unit:
            terms.append(unit["title"])
        alignment.append({
            "concept_id": concept_id,
            "catalog_title": concept.get("title"),
            "official_unit_id": unit_id,
            "official_unit_title": unit["title"] if unit else None,
            "official_printed_pages": unit["pages"] if unit else [],
            "topic_present": bool(unit),
            "objective_fit": status,
            "evidence_text_line": first_line(source_text, terms, start=grade8_start, end=grade8_end),
            "limitation": limitation,
        })

    missing = [
        {"id": unit["id"], "title": unit["title"], "printed_pages": unit["pages"]}
        for unit in OFFICIAL_UNITS if unit["id"] not in mapped_units
    ]
    direct_or_partial = sum(item["topic_present"] for item in alignment)
    report = {
        "schema_version": 1,
        "id": "khtn8-curriculum-alignment-v1-20260906",
        "created_at_utc": retrieved,
        "status": "REFERENCE_ONLY_CURRICULUM_ALIGNMENT",
        "purpose": "Audit catalog scope against the official Grade 8 KHTN program before model retraining.",
        "source": {
            "publisher": "Bộ Giáo dục và Đào tạo Việt Nam",
            "title": "Chương trình giáo dục phổ thông môn Khoa học tự nhiên (Grade 8 section)",
            "url": args.source_url,
            "source_page_url": args.source_page_url,
            "host_institution": "THCS An Đồng / Hải Phòng mirror",
            "pdf_path": str(pdf),
            "pdf_sha256": pdf_hash,
            "bytes": pdf.stat().st_size,
            "pdf_page_count": pdf_page_count(pdf),
            "extracted_text_path": str(extracted),
            "extracted_text_sha256": text_hash,
            "retrieved_at_utc": retrieved,
            "grade8_pdf_pages": [43, 58],
            "grade8_printed_pages": [43, 58],
        },
        "rights": {
            "license": "UNVERIFIED_IN_SOURCE_MIRROR",
            "training_eligible": False,
            "redistribution_allowed": False,
            "basis": "Official curriculum reference only; the mirror does not establish a training or redistribution license.",
        },
        "official_units": OFFICIAL_UNITS,
        "catalog": {
            "content_id": content["id"],
            "content_sha256": content_hash,
            "concept_count": len(concepts),
            "topic_present_count": direct_or_partial,
            "topic_present_fraction": direct_or_partial / max(len(concepts), 1),
            "objective_fit_counts": {
                status: sum(item["objective_fit"] == status for item in alignment)
                for status in sorted({item["objective_fit"] for item in alignment})
            },
            "concepts": alignment,
        },
        "gaps": {
            "unrepresented_official_units": missing,
            "unrepresented_count": len(missing),
            "priority_gaps": [
                "reaction_rate_catalyst",
                "archimedes",
                "electricity_static_effects",
                "thermal_expansion",
                "homeostasis",
                "skin_thermoregulation",
                "reproduction_health",
                "natural_balance_environment",
            ],
        },
        "model_action": {
            "selected_strategy": "frozen multilingual E5 retrieval with explicit scope gate and score-plus-margin abstention",
            "next_data_action": "expand the concept ontology and collect independently reviewed, rights-authorized observations for the missing units",
            "training_decision": "HOLD_NEW_TRAINING_UNTIL_ALIGNMENT_AND_REVIEWED_DATA_ARE_READY",
            "reason": "The current 30-label catalog covers topics but only partially represents official Grade 8 learning objectives; additional synthetic rows would reinforce the wrong coverage boundary.",
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--extracted-text", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-url", default="https://admintruong.haiphong.shieldix.app/data/haiphong/thcsandong/2023_6/1/11-ctkhoa-hoc-tu-nhien_16202320.pdf")
    parser.add_argument("--source-page-url", default="https://thcsandong.haiphong.edu.vn/van-ban-bo-gddt/chuong-trinh-giao-duc-pho-thong-mon-khoa-hoc-tu-nhien-ban-hanh-kem-theo-thong-t/vbctmb/20343/91434")
    parser.add_argument("--retrieved-at")
    parsed = parser.parse_args()
    result = build(parsed)
    print(json.dumps({
        "output": str(parsed.output),
        "pdf_sha256": result["source"]["pdf_sha256"],
        "content_sha256": result["catalog"]["content_sha256"],
        "concept_count": result["catalog"]["concept_count"],
        "unrepresented_official_units": result["gaps"]["unrepresented_count"],
    }, ensure_ascii=False))
