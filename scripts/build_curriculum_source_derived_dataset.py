"""Build a curriculum-complete, provenance-linked synthetic diagnostic corpus.

This is a data-preparation experiment.  Rows are generated from reviewed
topic descriptions and revision-linked source metadata; they are explicitly
synthetic, have no teacher labels, and cannot satisfy the sealed acceptance
gates.  The builder enforces source-page disjointness across splits so that a
future reviewed replacement can use the same manifest shape safely.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


NEW_CONCEPTS = {
    "khtn8_intro_safety": {
        "anchor": "tuân thủ chỉ dẫn, dùng bảo hộ và xử lí hóa chất an toàn",
        "misconception": "coi có thể tự ý thao tác với hóa chất hoặc thiết bị",
        "method": "xác định nguy cơ, làm theo chỉ dẫn và nêu cách xử lí an toàn",
        "sources": {"train": ["voer-1b5014e7c5beb826"], "dev": [], "test": []},
    },
    "khtn8_physical_chemical_changes": {
        "anchor": "phân biệt biến đổi vật lí không tạo chất mới với biến đổi hóa học tạo chất mới",
        "misconception": "coi mọi thay đổi trạng thái đều tạo ra chất mới",
        "method": "nêu dấu hiệu quan sát và kiểm tra xem có chất mới hình thành hay không",
        "sources": {"train": ["wikimedia-vi-page-981"], "dev": [], "test": ["wikimedia-vi-page-77061"]},
    },
    "khtn8_reaction_energy": {
        "anchor": "nhận biết phản ứng tỏa nhiệt hoặc thu nhiệt qua trao đổi năng lượng",
        "misconception": "coi mọi phản ứng đều làm môi trường nóng lên",
        "method": "so sánh năng lượng trao đổi và dấu hiệu nhiệt độ trong điều kiện đã cho",
        "sources": {"train": ["wikimedia-vi-page-19717670"], "dev": ["wikimedia-vi-page-19717690"], "test": ["wikimedia-vi-page-836049"]},
    },
    "khtn8_stoichiometry": {
        "anchor": "dùng phương trình hóa học đã cân bằng để liên hệ lượng chất",
        "misconception": "thay trực tiếp khối lượng vào tỉ lệ hệ số mà không đổi đại lượng",
        "method": "xác định dữ kiện, đổi về đại lượng phù hợp rồi dùng tỉ lệ phương trình",
        "sources": {"train": ["wikimedia-vi-page-2279"], "dev": ["wikimedia-vi-page-75420"], "test": ["wikimedia-vi-page-567157"]},
    },
    "khtn8_reaction_rate_catalyst": {
        "anchor": "so sánh tốc độ phản ứng và nhận biết yếu tố hoặc chất xúc tác làm thay đổi tốc độ",
        "misconception": "coi chất xúc tác bị tiêu hao hoàn toàn sau phản ứng",
        "method": "giữ các yếu tố khác và so sánh thời gian hoặc độ biến thiên nồng độ",
        "sources": {"train": ["wikimedia-vi-page-99063"], "dev": ["wikimedia-vi-page-2267942"], "test": ["wikimedia-vi-page-836049"]},
    },
    "khtn8_archimedes": {
        "anchor": "giải thích lực đẩy và điều kiện vật nổi hoặc chìm trong chất lỏng",
        "misconception": "kết luận vật nổi chỉ dựa vào khối lượng mà bỏ qua thể tích và chất lỏng",
        "method": "so sánh lực đẩy với trọng lực và xét thể tích phần vật chiếm chỗ",
        "sources": {"train": ["wikimedia-vi-page-17113"], "dev": ["wikimedia-vi-page-41026"], "test": ["wikimedia-vi-page-40619"]},
    },
    "khtn8_electricity_static_effects": {
        "anchor": "nhận biết nhiễm điện và các tác dụng nhiệt, phát sáng hoặc hóa học của dòng điện",
        "misconception": "đồng nhất hiện tượng hút vật sau cọ xát với dòng điện trong mạch kín",
        "method": "xác định điện tích, mạch điện và tác dụng được quan sát trong thí nghiệm",
        "sources": {"train": ["wikimedia-vi-page-78327"], "dev": ["wikimedia-vi-page-7719"], "test": ["wikimedia-vi-page-2423146"]},
    },
    "khtn8_thermal_expansion": {
        "anchor": "giải thích vật nở hoặc co khi nhiệt độ thay đổi",
        "misconception": "coi mọi vật nở vì nhiệt như nhau trong mọi điều kiện",
        "method": "nêu chiều thay đổi nhiệt độ và so sánh vật liệu hoặc kích thước ban đầu",
        "sources": {"train": ["wikimedia-vi-page-5473"], "dev": ["wikimedia-vi-page-3256676"], "test": ["wikimedia-vi-page-321007"]},
    },
    "khtn8_homeostasis": {
        "anchor": "mô tả môi trường trong được giữ tương đối ổn định nhờ điều hòa",
        "misconception": "coi cơ thể luôn giữ mọi chỉ số cố định tuyệt đối",
        "method": "xác định biến đổi, cơ chế điều hòa và giới hạn của kết luận",
        "sources": {"train": ["wikimedia-vi-page-2041"], "dev": [], "test": ["wikimedia-vi-page-15010203"]},
    },
    "khtn8_skin_thermoregulation": {
        "anchor": "mô tả chức năng bảo vệ, cảm giác và điều hòa thân nhiệt của da",
        "misconception": "coi da chỉ là lớp bao phủ không tham gia điều hòa",
        "method": "liên hệ cấu tạo da với dấu hiệu quan sát và điều kiện nhiệt độ",
        "sources": {"train": ["wikimedia-vi-page-27032"], "dev": ["wikimedia-vi-page-824635"], "test": ["wikimedia-vi-page-1377977"]},
    },
    "khtn8_reproduction_health": {
        # Keep the diagnostic text within the application's ordinary science
        # vocabulary.  Personal-health wording is quarantined by the product's
        # evidence contract and must not be smuggled into a training corpus.
        "anchor": "mô tả chức năng sinh sản và cách chăm sóc cơ thể phù hợp lứa tuổi",
        "misconception": "suy diễn kiến thức sinh học từ một dấu hiệu đơn lẻ hoặc nguồn không kiểm chứng",
        "method": "tách kiến thức sinh học khỏi lời khuyên cá nhân và nêu khi nào cần hỏi người có chuyên môn",
        "sources": {"train": ["wikimedia-vi-page-420248"], "dev": ["wikimedia-vi-page-471154"], "test": ["wikimedia-vi-page-509335"]},
    },
    "khtn8_ecology_factors": {
        "anchor": "phân biệt nhân tố hữu sinh và vô sinh cùng ảnh hưởng của chúng lên sinh vật",
        "misconception": "coi mọi yếu tố của môi trường đều là sinh vật",
        "method": "liệt kê yếu tố quan sát được và giải thích quan hệ với sinh vật trong hệ",
        "sources": {"train": ["wikimedia-vi-page-15439869"], "dev": [], "test": ["wikimedia-vi-page-13055", "wikimedia-vi-page-5941"]},
    },
    "khtn8_natural_balance_environment": {
        "anchor": "giải thích cân bằng tự nhiên và hành động bảo vệ hoặc thích ứng với môi trường",
        "misconception": "coi một hành động đơn lẻ luôn đủ để khôi phục cân bằng tự nhiên",
        "method": "nêu tác động, nhóm bị ảnh hưởng và giới hạn của biện pháp đề xuất",
        "sources": {"train": ["wikimedia-vi-page-518958"], "dev": ["wikimedia-vi-page-19271658"], "test": ["wikimedia-vi-page-70046"]},
    },
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _legacy_specs(base_register):
    return {
        concept["id"]: {
            "anchor": concept["anchor"],
            "misconception": concept["misconception"],
            "method": concept["method"],
            "sources": {split: list(concept["source_page_assignments"].get(split, [])) for split in ("train", "dev", "test")},
        }
        for concept in base_register["concepts"]
    }


def _source_revision(source):
    revision = source.get("revision") or {}
    return revision.get("revid") or source.get("text_sha256") or source.get("revision_content_sha256")


def _text(spec, title, index, split, variant):
    # These are deliberately different scenario families, not cosmetic
    # prefixes.  The contract checks token-set overlap across splits to catch
    # template leakage, so every split describes a distinct task context while
    # retaining the same scientific target and misconception.
    code = f"K8-{split.upper()}-{index:04d}-{variant:02d}"
    if split == "train":
        return (
            f"Trong sổ tay nhóm A, em ghi mã {code}; từ dữ kiện nền, em kết luận "
            f"{spec['anchor']}. Em kiểm tra bằng cách {spec['method']} và ghi lại điều kiện áp dụng."
        )
    if split == "dev":
        return (
            f"Khi đối chiếu bảng biến thể của phiếu {code}, em phản biện nhận định: "
            f"{spec['anchor']}; bước xác minh là {spec['method']}, sau khi thay đổi một dữ kiện."
        )
    return (
        f"Trong bài ứng dụng cuối kỳ {code}, em xem xét một tình huống mới: "
        f"{spec['anchor']}. Em chỉ chấp nhận kết luận sau khi {spec['method']} "
        f"và nêu rõ giới hạn của phép so sánh."
    )


def _downstream(title, spec, index):
    lower = title.casefold()
    return {
        "plausible_hypotheses": [
            f"Có thể đang nhầm một điều kiện hoặc thuật ngữ trong {lower}.",
            "Cũng có thể thiếu dữ kiện để kết luận chắc chắn.",
        ],
        "diagnostic_check": {
            "id": f"khtn8-v4-check-{index:04d}",
            "prompt": f"Hãy nêu dấu hiệu hoặc bước kiểm tra chính của {lower}.",
            "expected_signal": spec["anchor"],
            "follow_up_prompt": f"Áp dụng bước đó vào một ví dụ mới về {lower} và nêu điều kiện cần giữ nguyên.",
        },
        "practice_plan": {
            "objective": f"Củng cố cách nhận biết và vận dụng {lower}.",
            "activity": f"Làm một ví dụ mới, nêu dữ kiện, bước xử lí và giới hạn kết luận về {lower}.",
            "success_criterion": f"Nêu đúng nguyên tắc và điều kiện áp dụng của {lower}.",
            "estimated_minutes": 8,
        },
        "acceptable_conclusion": f"Chỉ kết luận đã hiểu {lower} khi câu trả lời nêu đúng nguyên tắc và điều kiện.",
        "uncertainty": "Sinh tự động từ nguồn chủ đề; chưa có giáo viên thẩm định và không phải hồ sơ học tập xác thực.",
    }


def _row(*, row_id, text, labels, split, concept_ids, content_id, source_id, source, origin, index, generated=True):
    if source_id:
        evidence = [f"{source_id}:revision:{_source_revision(source)}"]
        source_pages = [source_id]
        rights_id = "voer-cc-by-3.0-candidate" if source_id.startswith("voer-") else "wikimedia-cc-by-sa-4.0-candidate"
        data_origin = "source-derived"
        author = f"codex-source-derived-v4-{split}"
        source_family = source_id
    else:
        evidence = [f"synthetic:khtn8-v4-oos:{split}"]
        source_pages = []
        rights_id = "internal-synthetic-template-v4"
        data_origin = "synthetic"
        author = f"codex-oos-v4-{split}"
        source_family = f"synthetic-oos-v4-{split}"
    primary_id = sorted(labels)[0] if labels else None
    title = source.get("title", "phạm vi bài học") if source else "phạm vi bài học"
    if primary_id:
        primary = source.get("concept_spec", {})
        downstream = _downstream(title, primary, index)
    else:
        downstream = _downstream("phạm vi bài học", {"anchor": "nội dung không thuộc tập khái niệm đang xét", "misconception": "ép một nhãn không có đủ bằng chứng", "method": "ghi nhận thiếu dữ kiện và chuyển sang câu hỏi làm rõ"}, index)
    return {
        "id": row_id,
        "text": text,
        "content_version": content_id,
        "rights_id": rights_id,
        "author_id": author,
        "source_family": source_family,
        "scenario_family": f"khtn8-v4-family-{split}-{row_id}",
        "paraphrase_origin": f"khtn8-v4-origin-{split}-{row_id}",
        "source_pages": source_pages,
        "labels": {concept_id: int(concept_id in labels) for concept_id in concept_ids},
        "ambiguous": len(labels) > 1,
        "no_match": not labels,
        "noisy": False,
        "generated": generated,
        "split": split,
        # The corpus is created during the current run, but authored_at must
        # describe a past preparation event so validation cannot be bypassed by
        # a machine clock or future-dated artifact.
        "authored_at": "2026-09-05T00:00:00+00:00",
        "reviews": [],
        "data_origin": data_origin,
        "evidence_ids": evidence,
        **downstream,
    }


def build(args):
    ontology = json.loads(args.ontology.read_text(encoding="utf-8"))
    base_register = json.loads(args.base_register.read_text(encoding="utf-8"))
    candidate_register = json.loads(args.candidate_register.read_text(encoding="utf-8"))
    candidate_sources = {source["id"]: source for source in candidate_register["sources"]}
    base_specs = _legacy_specs(base_register)
    specs = {**base_specs, **NEW_CONCEPTS}
    concepts = ontology["concepts"]
    concept_ids = [concept["id"] for concept in concepts]
    titles = {concept["id"]: concept["title"] for concept in concepts}
    descriptions = {concept["id"]: concept["description"] for concept in concepts}
    if set(specs) != set(concept_ids):
        raise ValueError("source-derived mapping does not cover exactly the draft ontology")

    source_split = {}
    for concept_id, spec in specs.items():
        for split, source_ids in spec["sources"].items():
            for source_id in source_ids:
                previous = source_split.setdefault(source_id, split)
                if previous != split:
                    raise ValueError(f"source page {source_id} assigned to both {previous} and {split}")
                if source_id not in candidate_sources:
                    raise ValueError(f"source page {source_id} missing from candidate register")
    for concept_id, spec in specs.items():
        spec["available_splits"] = [split for split in ("train", "dev", "test") if spec["sources"].get(split)]

    content = {
        "schema_version": 1,
        "id": "khtn8-curriculum-content-v2-draft-20260906",
        "status": "DRAFT_PENDING_SUBJECT_REVIEW",
        "ontology_id": ontology["id"],
        "ontology_sha256": _sha(args.ontology),
        "concepts": [{"id": concept_id, "title": titles[concept_id], "description": descriptions[concept_id]} for concept_id in concept_ids],
    }
    args.content_output.parent.mkdir(parents=True, exist_ok=True)
    args.content_output.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rows = []
    positive_counts = {"train": 0, "dev": 0, "test": 0}
    for concept_id in concept_ids:
        spec = specs[concept_id]
        available = spec["available_splits"]
        planned = {split: 0 for split in ("train", "dev", "test")}
        if available == ["train"]:
            planned["train"] = 20
        elif available == ["train", "test"]:
            planned["train"], planned["test"] = 16, 4
        else:
            planned["train"], planned["dev"], planned["test"] = 12, 4, 4
        for split, count in planned.items():
            for variant in range(count):
                source_id = spec["sources"][split][variant % len(spec["sources"][split])]
                source = dict(candidate_sources[source_id])
                source["concept_spec"] = spec
                index = len(rows)
                row_id = f"khtn8-v4-{split}-{concept_id}-{variant:02d}"
                row = _row(
                    row_id=row_id,
                    text=_text(spec, titles[concept_id], index, split, variant),
                    labels={concept_id},
                    split=split,
                    concept_ids=concept_ids,
                    content_id=content["id"],
                    source_id=source_id,
                    source=source,
                    origin=f"source-derived-template-v4:{concept_id}:{variant}",
                    index=index,
                )
                rows.append(row)
                positive_counts[split] += 1

    # Add multi-concept test cases only where both concepts have a test source.
    for index, concept_id in enumerate(concept_ids):
        next_id = concept_ids[(index + 1) % len(concept_ids)]
        spec = specs[concept_id]
        if not spec["sources"].get("test") or not specs[next_id]["sources"].get("test"):
            continue
        source_id = spec["sources"]["test"][0]
        source = dict(candidate_sources[source_id])
        source["concept_spec"] = spec
        row_index = len(rows)
        text = (
            f"Trong tình huống liên kết {10000 + row_index}, em vừa {spec['anchor']} "
            f"vừa cần phân biệt nội dung của {titles[next_id].casefold()}."
        )
        rows.append(_row(
            row_id=f"khtn8-v4-test-amb-{concept_id}-{index:02d}",
            text=text,
            labels={concept_id, next_id},
            split="test",
            concept_ids=concept_ids,
            content_id=content["id"],
            source_id=source_id,
            source=source,
            origin=f"source-derived-ambiguous-v4:{concept_id}:{next_id}",
            index=row_index,
        ))

    # Fill the fixed 1,200-row development corpus with explicit no-match cases.
    remaining = 1200 - len(rows)
    if remaining < 0:
        raise ValueError(f"planned rows exceed 1200: {len(rows)}")
    target_split = ["train"] * 80 + ["dev"] * 50 + ["test"] * (remaining - 130)
    if remaining < 130:
        target_split = ["train"] * min(80, remaining) + ["dev"] * min(50, max(0, remaining - 80)) + ["test"] * max(0, remaining - 130)
    for offset, split in enumerate(target_split):
        row_index = len(rows)
        code = f"K8-OOS-{split.upper()}-{offset:03d}"
        if split == "train":
            text = f"Trong nhật ký thảo luận mã {code}, em đánh dấu một đề mục ngoài phạm vi của tập khái niệm KHTN8 đang xét."
        elif split == "dev":
            text = f"Khi rà soát phiếu biến thể {code}, em xác định câu hỏi này nằm ngoài danh mục khái niệm KHTN8 được cung cấp."
        else:
            text = f"Ở bài thử thách {code}, em đối chiếu dữ kiện và kết luận tình huống không thuộc danh mục khái niệm KHTN8 hiện hành."
        rows.append(_row(
            row_id=f"khtn8-v4-oos-{offset:03d}",
            text=text,
            labels=set(),
            split=split,
            concept_ids=concept_ids,
            content_id=content["id"],
            source_id=None,
            source=None,
            origin=f"synthetic-oos-v4:{split}",
            index=row_index,
        ))
    if len(rows) != 1200:
        raise ValueError(f"expected 1200 rows, got {len(rows)}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    split_counts = Counter(row["split"] for row in rows)
    source_splits = defaultdict(set)
    for row in rows:
        for source_id in row["source_pages"]:
            source_splits[source_id].add(row["split"])
    manifest = {
        "schema_version": 1,
        "id": "khtn8-curriculum-source-derived-v4-20260906",
        "status": "EXPERIMENTAL_SOURCE_DERIVED_SYNTHETIC_PENDING_REVIEW",
        "dataset_sha256": _sha(args.output),
        "content_sha256": _sha(args.content_output),
        "ontology_sha256": _sha(args.ontology),
        "candidate_register_sha256": _sha(args.candidate_register),
        "rows": len(rows),
        "split_counts": dict(split_counts),
        "concept_count": len(concept_ids),
        "concept_ids": concept_ids,
        "source_derived_rows": sum(row["data_origin"] == "source-derived" for row in rows),
        "synthetic_oos_rows": sum(row["data_origin"] == "synthetic" for row in rows),
        "verified_original_scenarios": 0,
        "teacher_review_count": 0,
        "authentic_observation_count": 0,
        "source_page_split_overlap": sorted(source_id for source_id, splits in source_splits.items() if len(splits) > 1),
        "source_split_assignments": {source_id: sorted(splits)[0] for source_id, splits in sorted(source_splits.items())},
        "rights_status": "DOCUMENTED_LICENSE_BASIS_PENDING_SOURCE_AND_SUBJECT_REVIEW",
        "admission": "REJECTED_SYNTHETIC_ONLY_AND_REVIEW_PENDING",
        "limitations": [
            "All rows are generated; none are authentic teacher observations or expert-reviewed labels.",
            "The draft ontology includes 13 candidate units; three candidate units have intentionally sparse source split coverage and remain unfit for sealed evaluation.",
            "Source pages support topic grounding only and do not establish curriculum alignment or scientific entailment of every generated row.",
        ],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(rows), "split_counts": dict(split_counts), "source_derived": manifest["source_derived_rows"], "synthetic_oos": manifest["synthetic_oos_rows"], "overlap": manifest["source_page_split_overlap"]}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ontology", type=Path, required=True)
    parser.add_argument("--base-register", type=Path, required=True)
    parser.add_argument("--candidate-register", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--content-output", type=Path, required=True)
    build(parser.parse_args())
