"""Build the rights/provenance register and the draft KHTN-8 vocabulary.

The source bundle contains page metadata and current revisions, not a copied
textbook corpus.  The dataset builder uses the register to cite a page and
revision while generating clearly labelled synthetic observations.
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


WIKIMEDIA_LICENSE_URL = "https://meta.wikimedia.org/wiki/Terms_of_use/Creative_Commons_4.0/FAQ/en"
CC_GUIDANCE_URL = "https://creativecommons.org/using-cc-licensed-works-for-ai-training-2/"


CONCEPTS = [
    {"id": "chemical_reaction", "domain": "chemistry", "chapter": "Phản ứng hóa học", "title": "Phản ứng hóa học", "description": "Nhận biết chất tham gia, sản phẩm và dấu hiệu của phản ứng hóa học.", "anchor": "nhận biết chất tham gia và sản phẩm, mô tả sự biến đổi tạo chất mới", "misconception": "coi mọi sự thay đổi trạng thái là tạo ra chất mới", "method": "nêu chất ban đầu, sản phẩm và dấu hiệu quan sát được"},
    {"id": "conservation_mass", "domain": "chemistry", "chapter": "Phản ứng hóa học", "title": "Định luật bảo toàn khối lượng", "description": "Vận dụng tổng khối lượng chất tham gia bằng tổng khối lượng sản phẩm trong phản ứng kín.", "anchor": "tổng khối lượng trước phản ứng bằng tổng khối lượng sau phản ứng trong hệ kín", "misconception": "lấy khối lượng một chất thay cho tổng khối lượng", "method": "lập phương trình tổng khối lượng rồi thay các dữ kiện đã biết"},
    {"id": "chemical_equation", "domain": "chemistry", "chapter": "Phản ứng hóa học", "title": "Phương trình hóa học", "description": "Đọc công thức, chỉ số và hệ số trong phương trình hóa học.", "anchor": "hệ số đứng trước công thức biểu thị tỉ lệ số hạt hoặc số mol", "misconception": "đổi chỉ số trong công thức để cân bằng phương trình", "method": "giữ chỉ số công thức và điều chỉnh hệ số trước các chất"},
    {"id": "mol", "domain": "chemistry", "chapter": "Một số hợp chất thông dụng", "title": "Mol và lượng chất", "description": "Liên hệ số mol với số hạt và dữ kiện của chất.", "anchor": "mol là lượng chất chứa số hạt xác định và được dùng để đếm lượng chất", "misconception": "coi mol là đơn vị khối lượng hoặc thể tích", "method": "xác định đại lượng đã biết, chọn quan hệ mol phù hợp và ghi đơn vị"},
    {"id": "solution", "domain": "chemistry", "chapter": "Một số hợp chất thông dụng", "title": "Dung dịch", "description": "Phân biệt chất tan, dung môi và dung dịch trong hỗn hợp đồng nhất.", "anchor": "dung dịch gồm chất tan phân bố đồng nhất trong dung môi", "misconception": "gọi mọi hỗn hợp nhìn thấy nhiều pha là dung dịch", "method": "xác định chất tan, dung môi và kiểm tra tính đồng nhất"},
    {"id": "acid", "domain": "chemistry", "chapter": "Một số hợp chất thông dụng", "title": "Axit", "description": "Nhận biết tính chất và cách biểu diễn đơn giản của axit.", "anchor": "axit là nhóm chất có tính chất đặc trưng và có thể phản ứng theo điều kiện phù hợp", "misconception": "đồng nhất mọi chất có vị chua với axit dùng trong thí nghiệm", "method": "dựa vào công thức, chỉ thị hoặc phản ứng được cung cấp, không suy đoán bằng vị giác"},
    {"id": "base", "domain": "chemistry", "chapter": "Một số hợp chất thông dụng", "title": "Bazơ", "description": "Nhận biết bazơ và mô tả phản ứng hoặc chỉ thị phù hợp.", "anchor": "bazơ có tính chất đặc trưng và làm đổi màu một số chất chỉ thị", "misconception": "dùng cảm giác trơn để kết luận an toàn về bazơ", "method": "dùng công thức và phép thử được cho, tuân thủ điều kiện an toàn"},
    {"id": "ph", "domain": "chemistry", "chapter": "Một số hợp chất thông dụng", "title": "Thang pH", "description": "Đọc và so sánh độ axit hoặc bazơ từ giá trị pH.", "anchor": "giá trị pH dùng để mô tả môi trường axit, trung tính hoặc bazơ", "misconception": "kết luận pH lớn hơn luôn có tính axit mạnh hơn", "method": "so sánh giá trị pH với mốc trung tính theo quy ước đã học"},
    {"id": "oxide", "domain": "chemistry", "chapter": "Một số hợp chất thông dụng", "title": "Ôxít", "description": "Nhận dạng hợp chất ôxít và phân loại theo dữ kiện đã cho.", "anchor": "ôxít là hợp chất của oxygen với một nguyên tố khác", "misconception": "gọi mọi hợp chất có oxygen là ôxít", "method": "kiểm tra thành phần gồm oxygen và đúng một nguyên tố khác"},
    {"id": "salt", "domain": "chemistry", "chapter": "Một số hợp chất thông dụng", "title": "Muối", "description": "Nhận biết muối và liên hệ với phản ứng tạo muối.", "anchor": "muối là hợp chất ion có thể được tạo thành trong một số phản ứng axit-bazơ", "misconception": "đồng nhất muối ăn với mọi muối trong hóa học", "method": "đọc công thức và xét phản ứng hoặc ion được cung cấp"},
    {"id": "fertilizer", "domain": "chemistry", "chapter": "Một số hợp chất thông dụng", "title": "Phân bón hóa học", "description": "Nhận biết vai trò cung cấp chất dinh dưỡng của phân bón.", "anchor": "phân bón cung cấp một hoặc nhiều chất dinh dưỡng cần cho cây", "misconception": "càng bón nhiều phân thì cây luôn phát triển tốt hơn", "method": "đọc thành phần, nhu cầu cây và điều kiện sử dụng trước khi kết luận"},
    {"id": "density", "domain": "physics", "chapter": "Khối lượng riêng và áp suất", "title": "Khối lượng riêng", "description": "Tính và giải thích khối lượng riêng từ khối lượng và thể tích.", "anchor": "khối lượng riêng bằng khối lượng chia cho thể tích của cùng một vật", "misconception": "đổi ngược tử số và mẫu số trong công thức", "method": "đổi về đơn vị thống nhất rồi dùng d bằng m chia V và ghi đơn vị"},
    {"id": "pressure", "domain": "physics", "chapter": "Khối lượng riêng và áp suất", "title": "Áp suất", "description": "Liên hệ áp suất với áp lực và diện tích bị ép.", "anchor": "áp suất bằng áp lực chia cho diện tích bị ép", "misconception": "diện tích tiếp xúc lớn luôn làm áp suất lớn hơn", "method": "xác định áp lực và diện tích cùng đơn vị trước khi so sánh"},
    {"id": "liquid_pressure", "domain": "physics", "chapter": "Khối lượng riêng và áp suất", "title": "Áp suất chất lỏng", "description": "Mô tả sự phụ thuộc của áp suất chất lỏng vào độ sâu và chất lỏng.", "anchor": "áp suất chất lỏng tăng theo độ sâu trong cùng điều kiện", "misconception": "áp suất ở mọi điểm trong bình đều bằng nhau bất kể độ sâu", "method": "so sánh độ sâu và các yếu tố được giữ cố định"},
    {"id": "force_moment", "domain": "physics", "chapter": "Tác dụng làm quay của lực", "title": "Mômen lực", "description": "Giải thích tác dụng làm quay của lực qua cánh tay đòn.", "anchor": "tác dụng làm quay phụ thuộc vào lực và cánh tay đòn", "misconception": "chỉ độ lớn lực quyết định tác dụng làm quay", "method": "xác định trục quay, giá của lực và cánh tay đòn"},
    {"id": "current", "domain": "physics", "chapter": "Điện", "title": "Dòng điện", "description": "Nhận biết dòng điện và chiều quy ước của dòng điện.", "anchor": "dòng điện là sự chuyển dời có hướng của các hạt mang điện", "misconception": "đồng nhất chiều dòng điện quy ước với chiều chuyển động electron trong kim loại", "method": "phân biệt hạt mang điện và chiều quy ước trong mạch"},
    {"id": "circuit", "domain": "physics", "chapter": "Điện", "title": "Mạch điện", "description": "Đọc sơ đồ và điều kiện để mạch điện hoạt động.", "anchor": "mạch điện cần đường dẫn kín và các bộ phận được nối phù hợp", "misconception": "mạch hở vẫn làm thiết bị hoạt động bình thường", "method": "kiểm tra nguồn, dây dẫn, thiết bị và trạng thái kín của mạch"},
    {"id": "voltage", "domain": "physics", "chapter": "Điện", "title": "Hiệu điện thế", "description": "Đọc hiệu điện thế và cách mắc dụng cụ đo.", "anchor": "hiệu điện thế giữa hai điểm được đo bằng vôn kế mắc song song", "misconception": "mắc vôn kế nối tiếp như ampe kế", "method": "xác định hai điểm cần đo và mắc dụng cụ đúng sơ đồ"},
    {"id": "heat_energy", "domain": "physics", "chapter": "Nhiệt", "title": "Nhiệt năng", "description": "Liên hệ nhiệt năng với chuyển động của các hạt và sự truyền năng lượng.", "anchor": "nhiệt năng liên quan đến chuyển động của các hạt cấu tạo nên vật", "misconception": "vật nóng luôn có nhiệt năng nhỏ hơn vật lạnh vì kích thước khác nhau", "method": "xét trạng thái vật và điều kiện thay đổi nhiệt năng"},
    {"id": "heat_exchange", "domain": "physics", "chapter": "Nhiệt", "title": "Trao đổi nhiệt", "description": "Mô tả chiều truyền nhiệt và cân bằng nhiệt.", "anchor": "nhiệt truyền từ vật có nhiệt độ cao hơn sang vật có nhiệt độ thấp hơn cho đến cân bằng", "misconception": "vật lạnh truyền nhiệt cho vật nóng trong mọi trường hợp", "method": "so sánh nhiệt độ ban đầu và xác định hệ trao đổi"},
    {"id": "body_organization", "domain": "biology", "chapter": "Sinh học cơ thể người", "title": "Tổ chức cơ thể", "description": "Phân biệt tế bào, mô, cơ quan và hệ cơ quan.", "anchor": "các cấp tổ chức liên kết từ tế bào đến mô, cơ quan và hệ cơ quan", "misconception": "một cơ quan chỉ gồm một loại tế bào duy nhất", "method": "xác định cấp tổ chức dựa trên cấu tạo và chức năng"},
    {"id": "locomotor", "domain": "biology", "chapter": "Sinh học cơ thể người", "title": "Hệ vận động", "description": "Mô tả vai trò phối hợp của xương, khớp và cơ.", "anchor": "xương, khớp và cơ phối hợp tạo vận động và nâng đỡ cơ thể", "misconception": "xương tự co để tạo mọi chuyển động", "method": "nêu bộ phận tham gia và mối quan hệ co cơ, khớp, xương"},
    {"id": "digestive", "domain": "biology", "chapter": "Sinh học cơ thể người", "title": "Hệ tiêu hóa", "description": "Theo dõi đường đi của thức ăn và sự biến đổi trong hệ tiêu hóa.", "anchor": "thức ăn được biến đổi và hấp thụ qua các cơ quan của hệ tiêu hóa", "misconception": "mọi chất dinh dưỡng được hấp thụ ngay ở dạ dày", "method": "xác định cơ quan, quá trình biến đổi và vị trí hấp thụ"},
    {"id": "respiratory", "domain": "biology", "chapter": "Sinh học cơ thể người", "title": "Hệ hô hấp", "description": "Mô tả trao đổi khí và vai trò của hệ hô hấp.", "anchor": "hệ hô hấp đưa oxygen vào và thải carbon dioxide ra qua trao đổi khí", "misconception": "trao đổi khí chỉ xảy ra ở khoang mũi", "method": "phân biệt đường dẫn khí với bề mặt trao đổi khí"},
    {"id": "circulatory", "domain": "biology", "chapter": "Sinh học cơ thể người", "title": "Hệ tuần hoàn", "description": "Mô tả vai trò của tim, mạch máu và máu trong vận chuyển.", "anchor": "tim và mạch máu phối hợp vận chuyển máu trong cơ thể", "misconception": "động mạch luôn chứa máu giàu oxygen và tĩnh mạch luôn chứa máu ít oxygen", "method": "phân biệt mạch theo hướng dòng máu so với tim và điều kiện trao đổi khí"},
    {"id": "excretory", "domain": "biology", "chapter": "Sinh học cơ thể người", "title": "Hệ bài tiết", "description": "Nhận biết vai trò bài tiết và cân bằng môi trường trong.", "anchor": "hệ bài tiết loại bỏ một số sản phẩm chuyển hóa và góp phần giữ ổn định môi trường trong", "misconception": "bài tiết chỉ là thải phân ra khỏi cơ thể", "method": "phân biệt bài tiết với tiêu hóa và xác định sản phẩm được loại bỏ"},
    {"id": "nervous", "domain": "biology", "chapter": "Sinh học cơ thể người", "title": "Hệ thần kinh", "description": "Mô tả tiếp nhận kích thích và điều khiển hoạt động của cơ thể.", "anchor": "hệ thần kinh tiếp nhận, xử lí thông tin và điều khiển phản ứng", "misconception": "mọi phản ứng của cơ thể đều do cơ bắp tự phát không qua điều khiển", "method": "xác định kích thích, trung tâm xử lí và cơ quan đáp ứng"},
    {"id": "endocrine", "domain": "biology", "chapter": "Sinh học cơ thể người", "title": "Hệ nội tiết", "description": "Nhận biết vai trò của hormone và tuyến nội tiết.", "anchor": "tuyến nội tiết tiết hormone vào máu để điều hòa nhiều hoạt động", "misconception": "hormone chỉ tác động tại nơi tuyến tiết ra", "method": "phân biệt tuyến nội tiết và ngoại tiết, nêu vai trò hormone"},
    {"id": "ecosystem", "domain": "biology", "chapter": "Sinh vật và môi trường", "title": "Hệ sinh thái", "description": "Phân tích thành phần sinh vật, môi trường và quan hệ trong hệ sinh thái.", "anchor": "hệ sinh thái gồm quần xã sinh vật và môi trường vô sinh có tương tác", "misconception": "hệ sinh thái chỉ gồm các loài sinh vật", "method": "tách thành phần hữu sinh, vô sinh và mối quan hệ trao đổi"},
    {"id": "biodiversity", "domain": "biology", "chapter": "Sinh vật và môi trường", "title": "Đa dạng sinh học", "description": "Mô tả các mức độ và ý nghĩa của đa dạng sinh học.", "anchor": "đa dạng sinh học thể hiện ở sự đa dạng gene, loài và hệ sinh thái", "misconception": "chỉ số lượng cá thể của một loài là đủ để mô tả đa dạng sinh học", "method": "xác định mức độ đa dạng được hỏi và nêu ví dụ phù hợp"},
]


DOMAIN_POOLS = {
    "chemistry": {
        "train": ["Hóa học", "Nguyên tố hóa học", "Dung dịch", "Acid", "Base (hóa học)"],
        "dev": ["Oxide", "Muối (hóa học)", "Phân bón", "Mol"],
        "test": ["Phản ứng hóa học", "Định luật bảo toàn khối lượng", "Phương trình hóa học", "Khối lượng mol", "PH"],
    },
    "physics": {
        "train": ["Vật lý học", "Lực", "Điện"],
        "dev": ["Dòng điện", "Mạch điện", "Hiệu điện thế"],
        "test": ["Khối lượng riêng", "Áp suất", "Áp suất chất lỏng", "Mô men lực", "Nhiệt năng", "Trao đổi nhiệt", "Nhiệt dung riêng", "Công (vật lý học)"],
    },
    "biology": {
        "train": ["Sinh học", "Tế bào", "Mô", "Sinh vật"],
        "dev": ["Cơ quan (sinh học)", "Hệ cơ quan", "Hệ vận động", "Hệ tiêu hóa người", "Hệ hô hấp"],
        "test": ["Hệ tuần hoàn", "Hệ bài tiết", "Hệ thần kinh", "Hệ nội tiết", "Hệ sinh thái", "Quần thể (sinh học)", "Quần xã sinh học", "Đa dạng sinh học", "Môi trường"],
    },
}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def build(args):
    retrieved_at = args.retrieved_at or datetime.now(timezone.utc).isoformat()
    raw_path = args.raw_bundle
    raw = json.loads(raw_path.read_text())
    bundle_hash = sha256_bytes(raw_path.read_bytes())
    pages_by_title = {page["title"]: page for page in raw.get("query", {}).get("pages", [])}
    page_records = []
    excluded_requests = []
    for title, page in sorted(pages_by_title.items()):
        revision = (page.get("revisions") or [{}])[0]
        slot = revision.get("slots", {}).get("main", {})
        content = slot.get("content", "") or ""
        if page.get("missing") or not content.strip():
            excluded_requests.append({"title": title, "reason": "missing_or_empty_revision_payload"})
            continue
        page_records.append({
            "id": f"wikimedia-vi-page-{page['pageid']}",
            "publisher": "Wikimedia Foundation / Vietnamese Wikipedia",
            "title": title,
            "url": page.get("fullurl"),
            "retrieved_at_utc": retrieved_at,
            "license": "CC BY-SA 4.0 (page text; verify page history before reuse)",
            "license_url": WIKIMEDIA_LICENSE_URL,
            "ai_reuse_guidance_url": CC_GUIDANCE_URL,
            "revision": {"pageid": page["pageid"], "revid": revision.get("revid"), "timestamp": revision.get("timestamp"), "api_sha1": revision.get("sha1")},
            "revision_content_sha256": sha256_bytes(content.encode("utf-8")),
            "raw_bundle": {"path": str(raw_path), "sha256": bundle_hash},
            "coverage": "topic evidence only; no copied exercise or learner record",
            "training_eligible": True,
            "redistribution": "PENDING_LEGAL_REVIEW_FOR_DATASET_AND_MODEL; preserve attribution and share-alike obligations",
        })
    available = {record["title"] for record in page_records}
    for domain, pools in DOMAIN_POOLS.items():
        for split, titles in pools.items():
            missing = sorted(set(titles) - available)
            if missing:
                raise ValueError(f"source pool unavailable for {domain}/{split}: {missing}")
    concepts = []
    for concept in CONCEPTS:
        assignments = {}
        for split, titles in DOMAIN_POOLS[concept["domain"]].items():
            assignments[split] = [f"wikimedia-vi-page-{pages_by_title[title]['pageid']}" for title in titles]
        concepts.append({**concept, "source_page_assignments": assignments, "alignment": "DRAFT_PENDING_VIETNAMESE_KHTN8_SUBJECT_REVIEW"})
    source_register = {
        "schema_version": 1,
        "id": "khtn8-source-register-v1",
        "created_at_utc": retrieved_at,
        "purpose": "Rights-aware curriculum topic evidence and provenance for a synthetic Vietnamese Grade 8 KHTN ranker development corpus.",
        "rights_policy": "Only page text with an explicit reuse basis enters the local source-derived experiment. Public availability alone is not a license. NC sources and sources with unresolved reuse terms are reference-only/excluded.",
        "authoritative_curriculum_reference": {
            "id": "moet-ctgdpt-2018-2021-consolidated",
            "publisher": "Bộ Giáo dục và Đào tạo Việt Nam",
            "title": "Văn bản hợp nhất chương trình giáo dục phổ thông môn Khoa học tự nhiên",
            "url": "https://moet.gov.vn/content/vanban/Lists/VBPQ/Attachments/1453/vbhn-322018-202021-ttbgddt-trinh-ky-xt.pdf",
            "retrieval_status": "SEARCH_RESULT_REFERENCED_DIRECT_FETCH_REDIRECTED_404",
            "training_eligible": False,
            "use": "Reference-only topic/strand map; official source must be re-fetched and archived before any accepted curriculum claim.",
        },
        "raw_bundles": [{"path": str(raw_path), "sha256": bundle_hash, "bytes": raw_path.stat().st_size, "retrieved_at_utc": retrieved_at, "qc": {"requested_pages": len(pages_by_title), "included_nonempty_revisions": len(page_records), "excluded_missing_or_empty": len(excluded_requests)}}],
        "sources": page_records,
        "excluded_sources": [
            {"id": "openstax-current-textbooks", "publisher": "OpenStax", "url": "https://help.openstax.org/s/article/Licensing-information-of-OpenStax-textbooks", "license": "CC BY-NC-SA 4.0 for current textbook editions", "training_eligible": False, "reason": "Non-commercial terms and current OpenStax guidance restrict ingestion into generative AI offerings without permission; excluded from training until written permission and legal interpretation."},
            {"id": "phet-simulations", "publisher": "University of Colorado Boulder", "url": "https://phet.colorado.edu/hr/licensing", "license": "CC BY-NC 4.0 for regular HTML simulation files", "training_eligible": False, "reason": "Non-commercial terms; reference-only unless commercial/reuse permission is separately established."},
            {"id": "user-provided-pdfs", "publisher": "User-provided files", "url": None, "license": "UNCONFIRMED", "training_eligible": False, "reason": "Public availability does not establish reuse permission; retained in ml/source_intake.json as local reference-only."},
            *excluded_requests,
        ],
        "model_candidates": [
            {"id": "sentence-transformers-paraphrase-multilingual-minilm-l12-v2", "url": "https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "license": "Apache-2.0", "role": "unadapted/reproducibility baseline", "local_checkpoint_sha256": "107e710d9671953f77cee22b07015538af96b264040a26ea16a3b135fb79b4b2"},
            {"id": "vinai-phobert-base", "url": "https://huggingface.co/vinai/phobert-base", "license": "MIT (model card)", "role": "Vietnamese-specific encoder candidate", "local_checkpoint_sha256": None, "training_status": "candidate_not_downloaded"},
            {"id": "sentence-transformers-paraphrase-multilingual-mpnet-base-v2", "url": "https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2", "license": "Apache-2.0", "role": "larger multilingual encoder candidate", "local_checkpoint_sha256": None, "training_status": "candidate_not_downloaded"},
            {"id": "qwen2.5-1.5b-instruct", "url": "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct", "license": "Apache-2.0 (model card/repository)", "role": "grounded instruction-model candidate", "local_checkpoint_sha256": None, "training_status": "candidate_not_downloaded; prompt/evaluation cost and generation rights review pending"},
        ],
        "concepts": concepts,
        "limitations": [
            "Synthetic observations are not teacher-authored, learner-authenticated, or evidence of learning outcomes.",
            "The official curriculum PDF was not successfully archived this run; the mapping remains draft until the authoritative artifact is retrieved and reviewed.",
            "Wikimedia page text is a topic evidence source, not a substitute for subject-matter review or a school-approved assessment blueprint.",
            "Model/data redistribution remains pending legal review even where page-level CC BY-SA reuse is recorded.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(source_register, ensure_ascii=False, indent=2) + "\n")
    content = {
        "id": "khtn8-source-grounded-draft-v1",
        "status": "INTERNAL_DRAFT_PENDING_SUBJECT_REVIEW",
        "source_register_id": source_register["id"],
        "curriculum_reference_id": source_register["authoritative_curriculum_reference"]["id"],
        "alignment": "DRAFT_ONLY; not an official code list",
        "concepts": [{"id": c["id"], "title": c["title"], "description": c["description"], "source": ",".join(c["source_page_assignments"]["train"] + c["source_page_assignments"]["dev"] + c["source_page_assignments"]["test"])} for c in concepts],
        "evaluation_contract": {"observation_types": ["source-derived", "synthetic", "authentic"], "required_downstream_fields": ["evidence_ids", "plausible_hypotheses", "diagnostic_check", "practice_plan", "acceptable_conclusion", "uncertainty"], "review_status": "NO_TEACHER_REVIEWERS_REGISTERED"},
    }
    args.content.parent.mkdir(parents=True, exist_ok=True)
    args.content.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"register": str(args.output), "content": str(args.content), "source_bundle_sha256": bundle_hash, "included_pages": len(page_records), "excluded_requests": len(excluded_requests), "concepts": len(concepts)}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--retrieved-at")
    build(parser.parse_args())
