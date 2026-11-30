"""Durable draft generation/mapping and explicit teacher review."""

import time
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from khtn.domain.errors import require
from khtn.library import grounding, service, semantic
from khtn.library.contracts import Generate
from khtn.persistence import jobs


def enqueue(c, actor, body, settings):
    service.teacher(c, actor)
    service.quota(c, actor, "LIBRARY_MAP" if body.existing_question else "LIBRARY_GENERATE")
    passages = service.selected_passages(c, actor, body.selections, lock=True)
    if body.settings.provider == "external":
        require(
            service.policy(c, actor)["external_ai"],
            "EXTERNAL_AI_DENIED",
            "Chính sách trường chưa cho phép gửi tài liệu ra AI bên ngoài.",
            403,
        )
        require(
            bool(settings.library_provider_url and settings.library_provider_key.get_secret_value()),
            "PROVIDER_NOT_CONFIGURED",
            "Chưa cấu hình nhà cung cấp AI.",
            503,
        )
    reserve = 760000 if body.settings.provider == "external" else 0
    used = c.execute(
        "SELECT COALESCE(sum(COALESCE((metrics->>'reserved_tokens')::bigint,0)),0) AS n FROM durable_jobs "
        "WHERE tenant_id=%s AND created_at>=(date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC')",
        (actor.tenant_id,),
    ).fetchone()["n"]
    require(
        used + reserve <= service.policy(c, actor)["daily_token_limit"],
        "TOKEN_QUOTA",
        "Đã đạt ngân sách token trong ngày của trường.",
        429,
    )
    payload = body.model_dump(mode="json")
    payload["source_revisions"] = {str(p["document_id"]): p["document_revision"] for p in passages}
    payload["policy_version"] = service.policy(c, actor)["version"]
    queued = jobs.enqueue(
        c, actor, None, "LIBRARY_MAP" if body.existing_question else "LIBRARY_GENERATE", payload
    )
    c.execute(
        "UPDATE durable_jobs SET metrics=%s WHERE tenant_id=%s AND id=%s",
        (Jsonb({"reserved_tokens": reserve}), actor.tenant_id, UUID(queued["id"])),
    )
    return queued


def job_access(c, actor, job_id):
    service.teacher(c, actor)
    job = c.execute(
        "SELECT * FROM durable_jobs WHERE tenant_id=%s AND id=%s AND actor_id=%s AND kind LIKE 'LIBRARY_%%'",
        (actor.tenant_id, job_id, actor.user_id),
    ).fetchone()
    require(job, "NOT_FOUND", "Không tìm thấy tác vụ.", 404)
    if job["payload"].get("document_id"):
        service.document(c, actor, UUID(job["payload"]["document_id"]))
    for selection in job["payload"].get("selections", []):
        service.document(c, actor, UUID(selection["document_id"]))
    return job


def citations_read(c, actor, citations, *, active=False):
    passages = []
    for cite in citations:
        doc, v = service.version(
            c, actor, UUID(cite["document_id"]), UUID(cite["version_id"]), active=active, lock=active
        )
        row = c.execute(
            "SELECT * FROM library_passages WHERE tenant_id=%s AND id=%s AND version_id=%s",
            (actor.tenant_id, UUID(cite["passage_id"]), v["id"]),
        ).fetchone()
        require(row, "SOURCE_UNAVAILABLE", "Đoạn trích không còn khả dụng.", 409)
        passages.append({**row, "document_id": doc["id"], "document_revision": doc["revision"]})
    return passages


def question(c, actor, question_id, lock=False):
    service.teacher(c, actor)
    q = c.execute(
        "SELECT * FROM library_questions WHERE tenant_id=%s AND id=%s AND owner_id=%s"
        + (" FOR UPDATE" if lock else ""),
        (actor.tenant_id, question_id, actor.user_id),
    ).fetchone()
    require(q, "NOT_FOUND", "Không tìm thấy câu hỏi.", 404)
    passages = citations_read(c, actor, q["citations"])
    # Stored validation is historical evidence, not authority over current source integrity.
    validation = semantic.validate_saved(
        q["content"], q["citations"], passages, q["settings"], q["validation"]
    )
    require(
        validation.get("reason")
        not in {
            "CITATION_NOT_FOUND",
            "CITATION_LOCATION_MISMATCH",
            "CITATION_HASH_MISMATCH",
            "EXCERPT_MISMATCH",
        },
        "SOURCE_UNAVAILABLE",
        "Nguồn trích dẫn không còn khớp; cần kiểm tra lại câu hỏi.",
        409,
    )
    if q["content"]:
        q["validation"] = validation
    return q


def save_revision(c, actor, q):
    c.execute(
        "INSERT INTO library_question_revisions(tenant_id,question_id,revision,content,citations,validation) "
        "VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
        (
            actor.tenant_id,
            q["id"],
            q["revision"],
            Jsonb(q["content"]),
            Jsonb(q["citations"]),
            Jsonb(q["validation"]),
        ),
    )


def revise(c, actor, question_id, body, settings=None):
    q = question(c, actor, question_id, lock=True)
    require(
        q["revision"] == body.expected_revision, "REVISION_CONFLICT", "Câu hỏi đã thay đổi; hãy tải lại.", 409
    )
    passages = citations_read(c, actor, q["citations"])
    content = body.content.model_dump()
    validation = grounding.validate(content, q["citations"], passages)
    save_revision(c, actor, q)
    c.execute(
        "UPDATE library_questions SET content=%s,validation=%s,state='DRAFT',revision=revision+1,"
        "mapping_decision='PENDING',approved_by=NULL,approved_at=NULL WHERE tenant_id=%s AND id=%s",
        (Jsonb(content), Jsonb(validation), actor.tenant_id, question_id),
    )
    response = {
        "id": str(question_id),
        "revision": q["revision"] + 1,
        "state": "DRAFT",
        "validation": validation,
    }
    if q["settings"].get("provider") == "external":
        from khtn.domain.errors import DomainError
        from khtn.library.contracts import GenerationSettings

        validation = {"supported": False, "reason": "SEMANTIC_REVALIDATION_REQUIRED"}
        try:
            with c.transaction():
                generation = GenerationSettings.model_validate(
                    {k: q["settings"][k] for k in GenerationSettings.model_fields if k in q["settings"]}
                )
                request = Generate(
                    selections=q["settings"]["selections"],
                    settings=generation,
                    existing_question=content["question"],
                    existing_answer=content["answer"],
                )
                queued = enqueue(c, actor, request, settings)
                c.execute(
                    "UPDATE durable_jobs SET payload=payload || %s WHERE tenant_id=%s AND id=%s",
                    (
                        Jsonb(
                            {
                                "revalidate_question_id": str(question_id),
                                "expected_revision": q["revision"] + 1,
                                "review_content": content,
                                "review_citations": q["citations"],
                            }
                        ),
                        actor.tenant_id,
                        UUID(queued["id"]),
                    ),
                )
                response["revalidation_job_id"] = queued["id"]
        except DomainError as exc:
            validation["reason"] = exc.code
        c.execute(
            "UPDATE library_questions SET validation=%s WHERE tenant_id=%s AND id=%s",
            (Jsonb(validation), actor.tenant_id, question_id),
        )
        response["validation"] = validation
    return response


def decide(c, actor, question_id, body):
    q = question(c, actor, question_id, lock=True)
    require(
        q["revision"] == body.expected_revision, "REVISION_CONFLICT", "Câu hỏi đã thay đổi; hãy tải lại.", 409
    )
    if body.decision in {"ACCEPT", "APPROVE"}:
        passages = citations_read(c, actor, q["citations"], active=True)
        validation = semantic.validate_saved(
            q["content"], q["citations"], passages, q["settings"], q["validation"]
        )
        require(
            validation["supported"],
            "UNSUPPORTED_QUESTION",
            "Chưa xác minh được câu hỏi và đáp án từ đoạn trích.",
            409,
        )
    if body.decision == "APPROVE":
        require(
            q["mapping_decision"] == "ACCEPT",
            "REVIEW_REQUIRED",
            "Hãy xác nhận nguồn trước khi duyệt câu hỏi.",
            409,
        )
    save_revision(c, actor, q)
    state = "APPROVED" if body.decision == "APPROVE" else "DRAFT"
    c.execute(
        "UPDATE library_questions SET state=%s,mapping_decision=%s,revision=revision+1,approved_by=%s,approved_at="
        "CASE WHEN %s THEN now() ELSE NULL END WHERE tenant_id=%s AND id=%s",
        (
            state,
            "ACCEPT" if body.decision == "APPROVE" else body.decision,
            actor.user_id if state == "APPROVED" else None,
            state == "APPROVED",
            actor.tenant_id,
            question_id,
        ),
    )
    return {"id": str(question_id), "revision": q["revision"] + 1, "state": state}


def process_job(db, settings, actor, job):
    payload = job["payload"]
    started = time.monotonic()
    usage = {"input_tokens": 0, "output_tokens": 0}
    body = Generate.model_validate(
        {
            k: v
            for k, v in payload.items()
            if k
            not in {
                "source_revisions",
                "policy_version",
                "result",
                "revalidate_question_id",
                "expected_revision",
                "review_content",
                "review_citations",
                "provider_checkpoint",
            }
        }
    )

    def prepare(c):
        jobs.fence(c, job)
        passages = service.selected_passages(c, actor, body.selections, lock=True)
        require(
            all(
                payload["source_revisions"].get(str(p["document_id"])) == p["document_revision"]
                for p in passages
            ),
            "SOURCE_CHANGED",
            "Nguồn hoặc quyền chia sẻ đã thay đổi; hãy chọn lại.",
            409,
        )
        if body.settings.provider == "external":
            policy = service.policy(c, actor)
            require(
                policy["external_ai"] and policy["version"] == payload["policy_version"],
                "EXTERNAL_AI_DENIED",
                "Chính sách AI bên ngoài đã thay đổi.",
                403,
            )
        if payload.get("revalidate_question_id"):
            current = question(c, actor, UUID(payload["revalidate_question_id"]), lock=True)
            require(
                current["revision"] == payload["expected_revision"],
                "REVISION_CONFLICT",
                "Câu hỏi đã được sửa tiếp; bỏ kết quả kiểm tra cũ.",
                409,
            )
        return passages

    with db.transaction(actor) as c:
        passages = prepare(c)
    if payload.get("revalidate_question_id"):
        candidates = [{"content": payload["review_content"], "citations": payload["review_citations"]}]
        gap = None
    elif body.settings.provider == "external" and payload.get("provider_checkpoint"):
        checkpoint = payload["provider_checkpoint"]
        require(
            checkpoint["model"] == settings.library_provider_model
            and checkpoint["protocol"] == settings.library_provider_protocol
            and checkpoint["prompt_version"] == semantic.PROMPT_VERSION,
            "PROVIDER_CHECKPOINT_CHANGED",
            "Cấu hình AI đã thay đổi; tạo lại tác vụ.",
            409,
        )
        candidates, gap = checkpoint["candidates"], checkpoint["gap"]
    elif body.settings.provider == "external":
        from khtn.library.provider import generate_external

        existing = (
            {"question": body.existing_question, "answer": body.existing_answer}
            if body.existing_question
            else None
        )
        if existing:
            candidates, gap, usage = generate_external(settings, passages, body.settings, existing=existing)
            require(
                all(
                    c["content"]["question"] == existing["question"]
                    and c["content"]["answer"] == existing["answer"]
                    for c in candidates
                ),
                "MAPPING_CONTENT_CHANGED",
                "AI đã thay đổi câu hỏi/đáp án cần ghép nguồn.",
                422,
            )
        else:
            candidates, gap, usage = generate_external(settings, passages, body.settings)
    elif body.existing_question:
        content = {
            "question": body.existing_question,
            "answer": body.existing_answer,
            "explanation": "",
            "choices": [],
            "additions": "Teacher-authored question and answer.",
        }
        candidates = []
        for p in grounding.rank(passages, body.existing_question + " " + body.existing_answer)[:20]:
            for sentence in __import__("re").split(r"(?<=[.!?])\s+|\n+", p["text"]):
                cite = {
                    "document_id": str(p["document_id"]),
                    "version_id": str(p["version_id"]),
                    "passage_id": str(p["id"]),
                    "document_revision": p["document_revision"],
                    "location": p["location"],
                    "excerpt": sentence.strip(),
                    "passage_sha256": p["sha256"],
                }
                trial = {**content, "explanation": sentence.strip()}
                if grounding.validate(trial, [cite], passages)["supported"]:
                    candidates = [{"content": trial, "citations": [cite]}]
                    break
            if candidates:
                break
        gap = None if candidates else "NO_SUPPORTED_MATCH"
    else:
        candidates, gap = grounding.generate(passages, body.settings)
    if (
        body.settings.provider == "external"
        and not payload.get("revalidate_question_id")
        and not payload.get("provider_checkpoint")
    ):
        checkpoint = {
            "candidates": candidates,
            "gap": gap,
            "model": settings.library_provider_model,
            "protocol": settings.library_provider_protocol,
            "prompt_version": semantic.PROMPT_VERSION,
        }
        with db.transaction(actor) as c:
            prepare(c)
            c.execute(
                "UPDATE durable_jobs SET payload=payload || %s WHERE tenant_id=%s AND id=%s",
                (Jsonb({"provider_checkpoint": checkpoint}), actor.tenant_id, job["id"]),
            )
    validations = [grounding.validate(c["content"], c["citations"], passages) for c in candidates]
    for i, candidate in enumerate(candidates):
        if not semantic.format_valid(candidate["content"], body.settings):
            validations[i] = {"supported": False, "reason": "INVALID_QUESTION_FORMAT"}
    needs_review = [
        i
        for i, c in enumerate(candidates)
        if grounding.validate_citations(c["citations"], passages)["supported"]
        and semantic.format_valid(c["content"], body.settings)
    ]
    if body.settings.provider == "external" and needs_review:
        from khtn.library.provider import verify_external

        with db.transaction(actor) as c:
            passages = prepare(c)

        reviewed, review_usage = verify_external(
            settings, [candidates[i] for i in needs_review], passages, body.settings
        )
        for index, verdict in zip(needs_review, reviewed, strict=True):
            validations[index] = verdict
        usage = {key: usage[key] + review_usage[key] for key in usage}
    validated = []
    for candidate, validation in zip(candidates, validations, strict=True):
        if validation["supported"]:
            validated.append({**candidate, "validation": validation})
        else:
            gap = validation["reason"]
    with db.transaction(actor) as c:
        prepare(c)
        ids = []
        if payload.get("revalidate_question_id"):
            qid = UUID(payload["revalidate_question_id"])
            verdict = validations[0]
            c.execute(
                "UPDATE library_questions SET validation=%s WHERE tenant_id=%s AND id=%s AND revision=%s",
                (Jsonb(verdict), actor.tenant_id, qid, payload["expected_revision"]),
            )
            ids = [str(qid)]
            validated = []
        for candidate in validated:
            qid = uuid4()
            generation = {
                "context_manifest": candidate.get("context_manifest"),
                "provider_protocol": settings.library_provider_protocol
                if body.settings.provider == "external"
                else "local",
                **body.settings.model_dump(),
                "prompt_version": semantic.PROMPT_VERSION
                if body.settings.provider == "external"
                else grounding.PROMPT_VERSION,
                "model_version": settings.library_provider_model
                if body.settings.provider == "external"
                else "local-extractive-v1",
                "selections": [s.model_dump(mode="json") for s in body.selections],
            }
            c.execute(
                "INSERT INTO library_questions(tenant_id,id,owner_id,job_id,content,citations,settings,validation) "
                "VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    actor.tenant_id,
                    qid,
                    actor.user_id,
                    job["id"],
                    Jsonb(candidate["content"]),
                    Jsonb(candidate["citations"]),
                    Jsonb(generation),
                    Jsonb(candidate["validation"]),
                ),
            )
            ids.append(str(qid))
        result = {
            "question_ids": ids,
            "gap": gap,
            "requested_count": body.settings.count,
            "emitted_count": 0 if payload.get("revalidate_question_id") else len(ids),
            "reviewed_count": 1 if payload.get("revalidate_question_id") else 0,
            "abstained": not ids
            or bool(payload.get("revalidate_question_id") and not validations[0]["supported"]),
            "revalidation": bool(payload.get("revalidate_question_id")),
        }
        c.execute(
            "UPDATE durable_jobs SET payload=payload || %s WHERE tenant_id=%s AND id=%s",
            (Jsonb({"result": result}), actor.tenant_id, job["id"]),
        )
        c.execute(
            "UPDATE durable_jobs SET metrics=metrics || %s WHERE tenant_id=%s AND id=%s",
            (
                Jsonb(
                    {
                        **(usage if body.settings.provider != "external" else {}),
                        "processing_ms": round((time.monotonic() - started) * 1000, 2),
                        "emitted_count": result["emitted_count"],
                        "abstained": not ids,
                        "revalidation": bool(payload.get("revalidate_question_id")),
                    }
                ),
                actor.tenant_id,
                job["id"],
            ),
        )
        jobs.finish(c, job, "READY", result_id=job["id"])
    return {"id": str(job["id"]), "state": "READY", **result}
