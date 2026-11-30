from __future__ import annotations

import hashlib
import json

ADMISSION_VERSION = "training-admission-v1"
REQUIRED_RIGHTS_PURPOSE = "model-training"


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def content_admission_hash(content: dict) -> str:
    return hashlib.sha256(_canonical(content)).hexdigest()


def published_content_admission(content, *, experimental):
    if not isinstance(content, dict) or not content.get("id"):
        raise ValueError("Training content must declare a nonempty identity")
    status = content.get("status")
    if experimental:
        return {
            "version": ADMISSION_VERSION,
            "content_id": content["id"],
            "content_status": status,
            "published": status == "PUBLISHED",
            "experimental": True,
            "content_sha256": content_admission_hash(content),
        }
    if status != "PUBLISHED":
        raise ValueError("Reviewed training requires PUBLISHED content")
    if not content.get("concepts"):
        raise ValueError("Published training content requires a concept catalog")
    return {
        "version": ADMISSION_VERSION,
        "content_id": content["id"],
        "content_status": status,
        "published": True,
        "experimental": False,
        "content_sha256": content_admission_hash(content),
    }


def dataset_admission(report, *, experimental, ignored_codes=()):
    errors = list(report.get("errors", []))
    ignored = set(ignored_codes) if experimental else set()
    fatal = [error for error in errors if error.get("code") not in ignored]
    if fatal:
        raise ValueError("Dataset rejected: " + ",".join(sorted({error["code"] for error in fatal})))
    return {
        "version": ADMISSION_VERSION,
        "accepted": True,
        "experimental": experimental,
        "dataset_hash": report.get("dataset_hash"),
    }


ADMISSION_STATES = ("ADMITTED", "WITHDRAWN", "INVALIDATED")
DERIVED_KINDS = ("calibration", "checkpoint", "evaluation", "qualification")
ADMISSION_PURPOSES = ("training", "evaluation", "regression")
AUTHORIZED_RIGHTS = "AUTHORIZED"
SOURCE_WITHDRAWN = "SOURCE_WITHDRAWN"
SOURCE_UNAUTHORIZED = "SOURCE_UNAUTHORIZED"
PURPOSE_UNAUTHORIZED = "PURPOSE_UNAUTHORIZED"
DERIVED_KIND_INVALID = "DERIVED_KIND_INVALID"
ADMISSION_REQUIRED = "ADMISSION_REQUIRED"
DERIVED_PUBLICATION_WITHDRAWN_SOURCE = "DERIVED_PUBLICATION_WITHDRAWN_SOURCE"


def build_admission(*, source_ids, purpose, manifest_sha256, rights_status=AUTHORIZED_RIGHTS,
                    withdrawn_sources=()):
    blocked = sorted(set(source_ids) & set(withdrawn_sources))
    if blocked:
        raise ValueError(f"{SOURCE_WITHDRAWN}: " + ",".join(blocked))
    if rights_status != AUTHORIZED_RIGHTS:
        raise ValueError(SOURCE_UNAUTHORIZED)
    if purpose not in ADMISSION_PURPOSES:
        raise ValueError(PURPOSE_UNAUTHORIZED)
    return {
        "version": ADMISSION_VERSION,
        "source_ids": sorted(set(source_ids)),
        "purpose": purpose,
        "manifest_sha256": manifest_sha256,
        "rights_status": rights_status,
        "state": "ADMITTED",
        "admitted": True,
        "withdrawn_sources": [],
    }


def recheck_admission(admission, *, withdrawn_sources):
    if not admission or admission.get("admitted") is not True:
        return {"admitted": False, "state": "INVALIDATED", "reason": ADMISSION_REQUIRED,
                "blocked_sources": []}
    blocked = sorted(set(admission.get("source_ids", [])) & set(withdrawn_sources))
    if blocked:
        return {"admitted": False, "state": "WITHDRAWN", "reason": SOURCE_WITHDRAWN,
                "blocked_sources": blocked}
    return {"admitted": True, "state": "ADMITTED", "reason": None, "blocked_sources": []}


def derived_publication_admission(*, admission, artifact_kind, artifact_sources, withdrawn_sources,
                                  published_at="2026-09-11T00:00:00Z"):
    if artifact_kind not in DERIVED_KINDS:
        raise ValueError(DERIVED_KIND_INVALID)
    recheck = recheck_admission(admission, withdrawn_sources=withdrawn_sources)
    if not recheck["admitted"]:
        blocked = recheck["blocked_sources"] or sorted(set(artifact_sources) & set(withdrawn_sources))
        raise ValueError(f"{DERIVED_PUBLICATION_WITHDRAWN_SOURCE}: " + ",".join(blocked))
    blocked = sorted(set(artifact_sources) & set(withdrawn_sources))
    if blocked:
        raise ValueError(f"{DERIVED_PUBLICATION_WITHDRAWN_SOURCE}: " + ",".join(blocked))
    return {
        "version": ADMISSION_VERSION,
        "published": True,
        "state": "PUBLISHED",
        "artifact_kind": artifact_kind,
        "artifact_sources": sorted(set(artifact_sources)),
        "admission_source_ids": list(admission.get("source_ids", [])),
        "admission_manifest_sha256": admission.get("manifest_sha256"),
        "published_at": published_at,
    }
