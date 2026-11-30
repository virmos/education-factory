"""Loopback relevance inference process; unpromoted experiments require a flag."""

import argparse
import hashlib
import hmac
import json
import math
import threading
from pathlib import Path

import torch
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from khtn.ai.relevance_model import RelevanceModel, checkpoint_hash
from khtn.ai.scope_gate import classify_scope
from khtn.domain.evidence import flagged
from ml.embedding_retriever import EmbeddingRetriever, to_serving_score
from ml.selection import apply_conformal_policy
from ml.promotion_registry import verify_policy_binding, verify_promoted_release


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=500)
    content_id: str = Field(min_length=1, max_length=100)


def _load_margin_policy(path, checkpoint_sha256, content_id, catalog_sha256=None, production=False):
    """Load a policy bound to this exact model, content and runtime mode."""
    if path is None:
        return None
    document = json.loads(Path(path).read_text())
    expected_status = "PROMOTED_MARGIN_POLICY" if production else "DEVELOPMENT_ONLY_MARGIN_POLICY"
    if document.get("status") != expected_status:
        raise ValueError("Serving policy status is not valid for this runtime")
    if document.get("promotion_allowed") is not production:
        raise ValueError("Serving policy promotion flag is invalid")
    if document.get("checkpoint_sha256") != checkpoint_sha256:
        raise ValueError("Serving policy checkpoint does not match model")
    if document.get("content_id") != content_id:
        raise ValueError("Serving policy content does not match model")
    document_catalog_sha256 = document.get("catalog_sha256")
    if catalog_sha256 is None:
        if document_catalog_sha256 not in (None, ""):
            raise ValueError("Serving policy requires its prototype catalog")
    elif document_catalog_sha256 != catalog_sha256:
        raise ValueError("Serving policy catalog does not match prototype catalog")
    policy = document.get("policy")
    if policy is None and isinstance(document.get("selection"), dict):
        policy = document["selection"].get("policy")
    if not isinstance(policy, dict):
        raise ValueError("Serving policy is missing its selected policy")
    threshold = policy.get("threshold")
    margin = policy.get("margin")
    if (type(threshold) not in {int, float} or not math.isfinite(threshold)
            or not 0 <= threshold <= 1):
        raise ValueError("Serving policy threshold is invalid")
    if type(margin) not in {int, float} or not math.isfinite(margin) or not 0 <= margin <= 2:
        raise ValueError("Serving policy margin is invalid")
    return {"threshold": float(threshold), "margin": float(margin)}


def _load_conformal_policy(
    path,
    checkpoint_sha256,
    content_id,
    catalog_sha256=None,
    content_sha256=None,
    production=False,
):
    """Load a split-conformal set policy for the selected runtime mode.

    Calibration is useful only when it remains attached to the exact model,
    content vocabulary and optional prototype catalog used to produce it.
    Serving accepts the policy as an abstention contract, never as a claim
    that cosine scores are probabilities.
    """
    if path is None:
        return None
    document = json.loads(Path(path).read_text())
    expected_status = "PROMOTED_CONFORMAL_POLICY" if production else "DEVELOPMENT_ONLY_CONFORMAL_POLICY"
    if document.get("status") != expected_status:
        raise ValueError("Serving policy status is not valid for this runtime")
    if document.get("promotion_allowed") is not production:
        raise ValueError("Serving policy promotion flag is invalid")
    if document.get("checkpoint_sha256") != checkpoint_sha256:
        raise ValueError("Serving policy checkpoint does not match model")
    if document.get("content_id") != content_id:
        raise ValueError("Serving policy content does not match model")
    if content_sha256 is not None and document.get("content_sha256") != content_sha256:
        raise ValueError("Serving policy content hash does not match model")
    document_catalog_sha256 = document.get("catalog_sha256")
    if catalog_sha256 is None:
        if document_catalog_sha256 not in (None, ""):
            raise ValueError("Serving policy requires its prototype catalog")
    elif document_catalog_sha256 != catalog_sha256:
        raise ValueError("Serving policy catalog does not match prototype catalog")
    policy = document.get("policy")
    if policy is None and isinstance(document.get("selection"), dict):
        policy = document["selection"].get("policy")
    if not isinstance(policy, dict) or policy.get("policy_type") != "split_conformal_prediction_set":
        raise ValueError("Serving policy is missing its split-conformal policy")
    if policy.get("status") == "NO_FEASIBLE_POLICY" or policy.get("finite_sample_supported") is False:
        raise ValueError("Serving conformal policy was rejected during calibration")
    threshold = policy.get("effective_threshold")
    max_set_size = policy.get("max_set_size")
    if (type(threshold) not in {int, float} or not math.isfinite(threshold)
            or not 0 <= threshold <= 1):
        raise ValueError("Serving conformal threshold is invalid")
    if type(max_set_size) is not int or not 1 <= max_set_size <= 3:
        raise ValueError("Serving conformal set size is invalid")
    return {
        "effective_threshold": float(threshold),
        "max_set_size": max_set_size,
        "policy_type": "split_conformal_prediction_set",
    }


def _apply_margin_policy(scores, policy):
    """Return the threshold to expose for a candidate request.

    A failed margin check uses the existing bounded abstention contract: the
    scores remain inspectable, but threshold 1.0 prevents the adapter from
    emitting a concept suggestion.
    """
    if policy is None:
        return 0.5
    ranked = sorted(scores.values(), reverse=True)
    margin = ranked[0] - ranked[1] if len(ranked) > 1 else math.inf
    if margin < policy["margin"]:
        return 1.0
    return policy["threshold"]


def app_for(checkpoint, token, experimental=False, policy_path=None, catalog_path=None, release_path=None):
    manifest = json.loads((checkpoint / "manifest.json").read_text())
    actual, _ = checkpoint_hash(checkpoint)
    if actual != manifest["checkpoint_sha256"]:
        raise ValueError("Checkpoint failed integrity check")
    release = None
    if experimental:
        if manifest["status"] != "EXPERIMENTAL_NOT_PROMOTED":
            raise ValueError("Wrong experimental checkpoint state")
    else:
        release = verify_promoted_release(release_path, checkpoint)
    if len(token) < 32:
        raise ValueError("Private inference token must have at least 32 characters")
    concepts = manifest["concepts"]
    catalog = None
    catalog_sha256 = None
    content_sha256 = manifest.get("content_sha256")
    if catalog_path is not None:
        if manifest.get("objective") != "supervised_e5_contrastive":
            raise ValueError("Prototype catalogs are supported only for E5 retrieval checkpoints")
        catalog = json.loads(Path(catalog_path).read_text())
        if catalog.get("content_id") != manifest["content_id"]:
            raise ValueError("Prototype catalog content does not match checkpoint")
        if catalog.get("promotion_allowed") is not False or not str(catalog.get("status", "")).startswith("EXPERIMENTAL_"):
            raise ValueError("Prototype catalog must remain explicitly experimental")
        concepts = {
            concept_id: item.get("fields", [item["text"]])
            for concept_id, item in catalog.get("prototypes", {}).items()
        }
        if set(concepts) != set(manifest["concepts"]):
            raise ValueError("Prototype catalog concept vocabulary does not match checkpoint")
        catalog_sha256 = hashlib.sha256(Path(catalog_path).read_bytes()).hexdigest()
    elif content_sha256 is None and manifest.get("catalog_id") == "content-title-description-v1":
        # Older E5 manifests used catalog_sha256 for the inline content file.
        # Preserve that binding only when no external prototype catalog is in use.
        content_sha256 = manifest.get("catalog_sha256")
    margin_policy = None
    conformal_policy = None
    if release is not None:
        # A promoted registry always commits a policy artifact.  Require the
        # caller to supply that exact file before model construction; silently
        # falling back to the manifest threshold would bypass the acceptance
        # decision bound to the release.
        verify_policy_binding(release, policy_path)
    if policy_path is not None:
        policy_status = json.loads(Path(policy_path).read_text()).get("status")
        if policy_status in {"DEVELOPMENT_ONLY_MARGIN_POLICY", "PROMOTED_MARGIN_POLICY"}:
            margin_policy = _load_margin_policy(
                policy_path, actual, manifest["content_id"], catalog_sha256, production=release is not None
            )
        elif policy_status in {"DEVELOPMENT_ONLY_CONFORMAL_POLICY", "PROMOTED_CONFORMAL_POLICY"}:
            conformal_policy = _load_conformal_policy(
                policy_path,
                actual,
                manifest["content_id"],
                catalog_sha256,
                content_sha256,
                production=release is not None,
            )
        else:
            raise ValueError("Serving policy status is unsupported")

    torch.set_num_threads(2)
    if manifest.get("objective") == "supervised_e5_contrastive":
        retriever = EmbeddingRetriever(checkpoint, concepts, recipe="e5", device="cpu")

        def score_model(text):
            return {
                concept_id: to_serving_score(score)
                for concept_id, score in retriever.score(text).items()
            }

    else:
        model = RelevanceModel.load(checkpoint)

        def score_model(text):
            return model.score(text, concepts)

    lock = threading.Lock()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        try:
            if int(request.headers.get("content-length", "0")) > 4096:
                raise ValueError()
        except ValueError:
            return JSONResponse({"error": "SIZE"}, status_code=413)
        if not hmac.compare_digest(request.headers.get("authorization", ""), "Bearer " + token):
            return JSONResponse({"error": "AUTH"}, status_code=401)
        if len(await request.body()) > 4096:
            return JSONResponse({"error": "SIZE"}, status_code=413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.post("/rank")
    def rank(body: Input):
        if body.content_id != manifest["content_id"]:
            raise HTTPException(409, "CONTENT_VERSION")
        if flagged(body.text):
            raise HTTPException(422, "SENSITIVE_INPUT")
        decision = classify_scope(body.text, supported_topics=set(concepts))
        if not lock.acquire(blocking=False):
            raise HTTPException(503, "BUSY")
        try:
            # Scope is a separate, high-precision abstention policy. Returning
            # an in-contract zero vector keeps the adapter's manual fallback
            # behavior while preventing an out-of-scope note from becoming a
            # concept suggestion through a direct model call.
            if decision["status"] == "CANDIDATE":
                scores = score_model(body.text)
                if conformal_policy is not None:
                    conformal_result = apply_conformal_policy(scores, conformal_policy)
                    if conformal_result["accepted"]:
                        threshold = conformal_policy["effective_threshold"]
                    else:
                        # Keep the existing bounded response contract while
                        # making an empty or oversized set an unambiguous
                        # abstention for the adapter.
                        scores = {concept_id: 0.0 for concept_id in concepts}
                        threshold = 1.0
                elif margin_policy is None:
                    threshold = float(manifest.get("serving_threshold", 0.5))
                else:
                    threshold = _apply_margin_policy(scores, margin_policy)
            else:
                scores = {concept_id: 0.0 for concept_id in concepts}
                threshold = 1.0
        finally:
            lock.release()
        return {
            # The adapter uses this field to keep experimental runs out of a
            # production teacher workflow.  A promoted registry must therefore
            # change the externally visible mode as well as the loader gate.
            "mode": "TRAINED" if release is not None else "EXPERIMENTAL_TRAINED",
            "model_version": actual[:16],
            "checkpoint_sha256": actual,
            "content_id": manifest["content_id"],
            "catalog_id": catalog.get("id") if catalog else manifest.get("catalog_id"),
            "catalog_sha256": catalog_sha256 or manifest.get("catalog_sha256"),
            "scores": scores,
            "threshold": threshold,
        }

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--experimental", action="store_true")
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--release", type=Path)
    parser.add_argument("--port", type=int, default=8873)
    parser.add_argument("--token-file", type=Path, required=True)
    args = parser.parse_args()
    uvicorn.run(
        app_for(args.checkpoint, args.token_file.read_text().strip(), args.experimental, args.policy, args.catalog, args.release),
        host="127.0.0.1",
        port=args.port,
        access_log=False,
    )
