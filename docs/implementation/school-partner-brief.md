# Vietnam school partnership: concrete next inputs

Status: preparation only, 5 September 2026. No school, vendor or host has been
selected; no one has been contacted. Local work uses fictional records.

Choose a lower-secondary school with a Grade 8 KHTN teacher, a collaborating
Math teacher, a school administrator able to authorize vendor test access, and
a head/deputy head able to sponsor the evaluation. Begin with adult usability
sessions using fictional cases. This is a proposed selection profile, not an
assertion that a particular school has agreed.

Use the system the partner already operates. Two candidates for the interface
review are VNPT's vnEdu and Viettel's SMAS. VNPT describes vnEdu as a school
management ecosystem, and Viettel describes SMAS as school management software.
Their public product descriptions do **not** establish a supported third-party
API for this application. Sources checked: [VNPT vnEdu](https://namdinh.vnpt.vn/service/7957/3/mang-giao-duc-viet-nam-vnedu),
[Viettel SMAS](https://solutions.viettel.vn/vi/he-thong-quan-ly-nha-truong-smas).

An authorized school administrator should ask the existing vendor contact for:

1. Product/version and supported interface documentation; named school approval
   to read roster IDs and deliver approved comment drafts using fictional test records.
2. Test tenant, least-privilege scopes, documented authentication, rate limits,
   data contract, errors, versioning and a support/escalation owner.
3. Supported roster direction; item-level assessment retrieval if available;
   comment destination, draft/official distinction and authorized submitter.
4. Stable external IDs, class moves, duplicate/reference-key behavior, receipt
   and readback, timeout-after-commit recovery, conflict and partial rejection rules.
5. Data-processing terms, hosting/recipients, retention, token revocation and
   permissions for this exact test. A documented file exchange is acceptable
   only after the actual destination receipt/readback is captured and reconciled.

The implementation can prepare adapters/outbox mechanics before access. It must
not invent endpoints, scrape private portals or label an example CSV as vnEdu/SMAS
integration. The operator will fill `integrations/vendor-intake.json` once a
school/vendor supplies the facts. Credentials belong in an approved secret store.

| Required owner/input | Concrete deliverable | Gate it blocks |
| --- | --- | --- |
| School sponsor and product owner | Named partner, exact class/grade/use, approved test scope | G0, A3–A6 |
| Two curriculum reviewers | Original concept/path/template review, labels and adjudication | A1, A2, content publication |
| Independent education evaluation lead | Numeric educational effect rule, power/cluster plan, sealed protocol | A2/A6 |
| Qualified Vietnamese privacy/legal adviser | Current applicability assessment and completed required authorizations | A5, real data/study |
| Deployment/security owner and independent assessor | Host/region, OIDC, keys/private storage, assessed release and retest | A4, real study |
| Teachers agreeing to adult task evaluation | Actual paired tasks, prep/rework, quality review | A6 |

Default architecture proposal for review: one application and worker, PostgreSQL,
OIDC, private artifact/model storage and secrets, TLS termination, isolated test
and real-study tenants. Choose hosting region only after school/legal/security
review of actual processing and contracts; no cloud purchase or shared deployment
has been authorized. Local Docker is engineering verification only.

Suggested message for the user/school owner to send after choosing a partner:

> Chúng tôi đang xây dựng bản thử nghiệm hỗ trợ giáo viên KHTN lớp 8 tổng hợp
> minh chứng, phối hợp kiểm tra lại kỹ năng và chuẩn bị nhận xét có nguồn đối
> chiếu. Giai đoạn đầu chỉ dùng dữ liệu hư cấu và cần người phụ trách chuyên môn,
> quản trị hệ thống và lãnh đạo nhà trường cùng xác định quy trình thực tế.
> Xin xác nhận hệ thống quản lý hiện dùng, mẫu kết quả/nhận xét trống, và đầu mối
> có thể làm việc với nhà cung cấp về giao diện thử nghiệm được phép. Chưa thu
> thập dữ liệu học sinh hoặc tiến hành nghiên cứu khi chưa đủ phê duyệt.

This is a draft, not a sent message or an agreement. A recruitment deadline cannot
substitute for consent, rights, school authority or a positive study result.

## Current selection and demonstration preparation

The user confirmed on 5 September 2026 that no school/vendor is selected.
Use the [fictional-case evaluation sheet](demo-evaluation-sheet.md) to prepare
adult walkthroughs after participants agree. It records tasks, hints, failure,
rework and correctness observations without implying a field-study result.
No outreach, recruitment, recording or session has been conducted by this work.

## Researched shortlist — 6 September 2026

The [ML and school review](ml-school-review-20260906.md) recommends Nguyễn Tất
Thành at HNUE in Hanoi first, with THCS Nguyễn Văn Luông in HCMC as a second-site
candidate. It records official contacts, selection rationale, historical digital
activity, teacher metrics and a vendor-independent first phase. No outreach or
agreement exists. Keep the vendor intake pending until a participating school
confirms its current system and supported interface.
