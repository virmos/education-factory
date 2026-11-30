"""Create a source-grounded synthetic KHTN-8 ranking development dataset.

This is a deterministic template generator, not a teacher-data simulator.  It
never emits learner identifiers or copied source passages.  Every generated
in-scope row carries the page/revision used as topic evidence, while the
record remains labelled synthetic and subject to review.
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


NO_MATCH_TEMPLATES = [
    "Ở hoạt động {n}, em rút gọn một phân thức chứa biến.",
    "Ở hoạt động {n}, em tìm điều kiện xác định của biểu thức đại số.",
    "Ở hoạt động {n}, em phân biệt tử thức và mẫu thức.",
    "Ở hoạt động {n}, em chứng minh hai phân thức bằng nhau.",
    "Ở hoạt động {n}, em lập bảng số liệu cho một bài toán đại số.",
    "Ở hoạt động {n}, em xác định tọa độ của một điểm trên mặt phẳng.",
    "Ở hoạt động {n}, em đọc lịch học và ghi ngày vào sổ.",
    "Ở hoạt động {n}, em chuẩn bị giấy nháp trước giờ học.",
    "Ở hoạt động {n}, em tìm vị trí của phòng học trên sơ đồ trường.",
    "Ở hoạt động {n}, em kể đặc điểm của một nhân vật trong truyện.",
    "Ở hoạt động {n}, em tô màu biểu tượng trong phiếu hoạt động.",
    "Ở hoạt động {n}, em xác định thủ đô trên bản đồ.",
]


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def split_for(index: int, total: int = 36) -> str:
    if index < 16:
        return "train"
    if index < 20:
        return "dev"
    return "test"


def source_for(concept, split, source_by_id):
    assignments = concept["source_page_assignments"][split]
    source_id = assignments[concept["id_hash"] % len(assignments)]
    return source_id, source_by_id[source_id]


SPLIT_CONTEXT = {
    "train": "Sau phần luyện tập với ví dụ quen thuộc, em ghi lại cách làm.",
    "dev": "Sau khi đọc một đề bài biến thể, em giải thích lại cách làm bằng lời của mình.",
    "test": "Trong một tình huống ứng dụng mới ngoài ví dụ ban đầu, em tự chọn cách làm và nêu điều kiện.",
}


def synthetic_text(concept, index, variant, split):
    number = 100 + index * 7 + len(concept["id"])
    context = SPLIT_CONTEXT[split]
    if variant == 0:
        return f"{context} Trong ví dụ {number}, em nêu rằng {concept['anchor']}."
    if variant == 1:
        return f"{context} Khi làm phiếu {number}, em dùng cách {concept['method']}."
    if variant == 2:
        return f"{context} Ở tình huống {number}, em giải thích: {concept['anchor']}; sau đó {concept['method']}."
    if variant == 3:
        return f"{context} Trong lần làm bài {number}, em nhận ra mình từng {concept['misconception']}; em sửa bằng cách {concept['method']}."
    if variant == 4:
        return f"{context} Với câu hỏi {number}, em chưa chắc về việc {concept['misconception']}; cần kiểm tra lại cách {concept['method']}."
    return f"{context} Ở thẻ kiểm tra {number}, em phân biệt được vấn đề: {concept['anchor']}."


def downstream_fields(concept, index, *, ambiguous=False):
    title = concept["title"]
    return {
        "plausible_hypotheses": [
            f"Có thể đang nhầm một thuật ngữ hoặc quan hệ trong {title.lower()}.",
            "Cũng có thể cần kiểm tra cách đọc đề và điều kiện của ví dụ.",
        ],
        "diagnostic_check": {
            "id": f"khtn8-check-{concept['id']}-{index:02d}",
            "prompt": f"Hãy nêu một dấu hiệu hoặc bước kiểm tra chính của {title.lower()}.",
            "expected_signal": concept["anchor"],
            "follow_up_prompt": f"Hãy áp dụng bước đó vào một ví dụ mới về {title.lower()} và ghi điều kiện cần giữ nguyên.",
        },
        "practice_plan": {
            "objective": f"Củng cố cách nhận biết và vận dụng {title.lower()}.",
            "activity": f"Làm một ví dụ mới, nói rõ dữ kiện, bước xử lí và đơn vị hoặc điều kiện liên quan đến {title.lower()}.",
            "success_criterion": f"Nêu đúng nguyên tắc và giải thích được vì sao kết luận phù hợp với {title.lower()}.",
            "estimated_minutes": 8,
        },
        "acceptable_conclusion": f"Chỉ kết luận đã đạt yêu cầu về {title.lower()} khi câu trả lời nêu đúng nguyên tắc và điều kiện áp dụng.",
        "uncertainty": "Mẫu tổng hợp được sinh tự động; chưa có giáo viên thẩm định và không phải hồ sơ học tập xác thực.",
    }


def make_row(*, ident, text, labels, content_id, split, source_id=None, source=None, scenario_family, origin, index, concepts):
    if source_id:
        page = source["revision"]["pageid"]
        revision = source["revision"]["revid"]
        evidence_ids = [f"{source_id}:revision:{revision}"]
        source_pages = [source_id]
        rights_id = "wikimedia-cc-by-sa-4.0"
        data_origin = "source-derived"
    else:
        evidence_ids = ["synthetic:no-match-template-v1"]
        source_pages = []
        rights_id = "internal-synthetic-template-v1"
        data_origin = "synthetic"
    primary = concepts[sorted(labels)[0]] if labels else {
        "id": "no_match",
        "title": "phạm vi bài học",
        "anchor": "nhận ra rằng nội dung không thuộc tập khái niệm KHTN8 đang được xét",
        "method": "ghi nhận không có khái niệm phù hợp và không đề xuất nhãn",
    }
    result = {
        "id": ident,
        "text": text,
        "content_version": content_id,
        "rights_id": rights_id,
        "author_id": "codex-synthetic-generator-v1",
        "source_family": f"{source_id or 'synthetic-no-match'}",
        "scenario_family": scenario_family,
        "paraphrase_origin": origin,
        "source_pages": source_pages,
        "labels": {concept_id: int(concept_id in labels) for concept_id in concepts},
        "ambiguous": len(labels) > 1,
        "no_match": not labels,
        "noisy": False,
        "generated": True,
        "split": split,
        "authored_at": "2026-09-05T14:00:00+00:00",
        "reviews": [],
        "data_origin": data_origin,
        "evidence_ids": evidence_ids,
        **downstream_fields(primary, index, ambiguous=len(labels) > 1),
    }
    return result


def build(args):
    register = json.loads(args.register.read_text())
    content = json.loads(args.content.read_text())
    source_by_id = {source["id"]: source for source in register["sources"]}
    concepts = {concept["id"]: concept for concept in register["concepts"]}
    if set(concepts) != {item["id"] for item in content["concepts"]}:
        raise ValueError("register/content concept vocabularies differ")
    domain_split_pages = {}
    for concept in concepts.values():
        for split, ids in concept["source_page_assignments"].items():
            domain_split_pages.setdefault(split, set()).update(ids)
    if set(domain_split_pages["train"]) & set(domain_split_pages["dev"]):
        raise ValueError("train/dev source-page overlap")
    if set(domain_split_pages["train"]) & set(domain_split_pages["test"]):
        raise ValueError("train/test source-page overlap")
    if set(domain_split_pages["dev"]) & set(domain_split_pages["test"]):
        raise ValueError("dev/test source-page overlap")
    concept_list = list(register["concepts"])
    for concept in concept_list:
        concept["id_hash"] = sum(ord(char) for char in concept["id"])
    rows = []
    # Freeze the prospective test IDs before emitting train/dev rows.  The
    # frozen manifest records this order and the test-set ID digest.
    test_ids = [f"khtn8-sg-{concept['id']}-{i:02d}" for concept in concept_list for i in range(20, 26)]
    test_ids.extend(f"khtn8-amb-{concept['id']}-{i:02d}" for concept in concept_list for i in range(4))
    test_ids.extend(f"khtn8-oos-{i:03d}" for i in range(100, 300))
    test_ids_hash = hashlib.sha256("\n".join(test_ids).encode()).hexdigest()
    for concept in concept_list:
        for index in range(26):
            split = split_for(index)
            source_id, source = source_for(concept, split, source_by_id)
            labels = {concept["id"]}
            text = synthetic_text(concept, index, index % 6, split)
            rows.append(make_row(ident=f"khtn8-sg-{concept['id']}-{index:02d}", text=text, labels=labels,
                                 content_id=content["id"], split=split, source_id=source_id, source=source,
                                 scenario_family=f"khtn8-family-{concept['id']}-{index % 6}",
                                 origin=f"source-grounded-template-v1:{concept['id']}:{index % 6}", index=index,
                                 concepts=concepts))
        next_concept = concept_list[(concept_list.index(concept) + 1) % len(concept_list)]
        for index in range(4):
            case_index = 36 + index
            split = "test"
            source_id, source = source_for(concept, split, source_by_id)
            text = (f"{SPLIT_CONTEXT[split]} Trong bài liên kết {1000 + case_index + len(concept['id'])}, "
                    f"em vừa {concept['anchor']}, đồng thời {next_concept['anchor']}.")
            rows.append(make_row(ident=f"khtn8-amb-{concept['id']}-{index:02d}", text=text,
                                 labels={concept["id"], next_concept["id"]}, content_id=content["id"], split=split,
                                 source_id=source_id, source=source,
                                 scenario_family=f"khtn8-ambiguous-family-{concept['id']}",
                                 origin=f"source-grounded-ambiguous-template-v1:{concept['id']}", index=case_index,
                                 concepts=concepts))
    for index in range(300):
        split = "train" if index < 60 else "dev" if index < 100 else "test"
        text = f"{SPLIT_CONTEXT[split]} {NO_MATCH_TEMPLATES[index % len(NO_MATCH_TEMPLATES)].format(n=2000 + index)}"
        rows.append(make_row(ident=f"khtn8-oos-{index:03d}", text=text, labels=set(), content_id=content["id"],
                             split=split, scenario_family=f"khtn8-oos-family-{index % len(NO_MATCH_TEMPLATES)}",
                             origin=f"synthetic-oos-template-v1:{index % len(NO_MATCH_TEMPLATES)}", index=index, concepts=concepts))
    if len(rows) != 1200:
        raise ValueError(f"expected 1200 rows, got {len(rows)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    split_counts = {}
    origin_counts = {}
    for row in rows:
        split_counts[row["split"]] = split_counts.get(row["split"], 0) + 1
        origin_counts[row["data_origin"]] = origin_counts.get(row["data_origin"], 0) + 1
    manifest = {
        "schema_version": 1,
        "id": "khtn8-source-grounded-synthetic-v1",
        "status": "EXPERIMENTAL_SYNTHETIC_ONLY",
        "dataset_sha256": file_hash(args.output),
        "source_register_sha256": file_hash(args.register),
        "content_sha256": file_hash(args.content),
        "rows": len(rows),
        "template_family_count": len({r["scenario_family"] for r in rows}),
        "verified_original_scenarios": 0,
        "split_counts": split_counts,
        "origin_counts": origin_counts,
        "test_frozen_before_augmentation": False,
        "independent_test": False,
        "admission": "REJECTED_SHARED_GENERATOR_AND_TEMPLATE_FAMILIES",
        "test_id_sha256": test_ids_hash,
        "test_ids": test_ids,
        "source_page_split_overlap": [],
        "teacher_review_count": 0,
        "authentic_observation_count": 0,
        "rights_status": "WIKIMEDIA_PAGE_LICENSE_RECORDED; MODEL_AND_DATASET_REDISTRIBUTION_PENDING_LEGAL_REVIEW",
        "selection": "Source-page-disjoint train/dev/test pools; no source text copied into observations; template-generated rows only.",
        "limitations": [
            "All 1,200 records are synthetic and generated by one code path; they are not teacher-authored or learner-authenticated.",
            "The source pages support topic grounding but do not establish the official KHTN-8 assessment blueprint.",
            "No teacher review, adjudication, authentic outcome, school authorization, or model promotion evidence exists.",
        ],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"dataset": str(args.output), "manifest": str(args.manifest), "rows": len(rows), "split_counts": split_counts, "origin_counts": origin_counts, "test_id_sha256": test_ids_hash}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    build(parser.parse_args())
