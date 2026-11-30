"""Bounded inference adapter; unexpected provenance or output becomes manual choice."""

import math
import time
import httpx
from khtn.ai.scope_gate import classify_scope


def suggest(text, concepts, content_id, settings, transport=None):
    started = time.perf_counter()
    fallback = {"mode": "MANUAL", "reason": "MODEL_UNAVAILABLE", "items": [], "model_version": None}
    if not settings.ranker_url or settings.model_version == "unavailable":
        return fallback
    decision = classify_scope(text, supported_topics=set(concepts))
    if decision["status"] != "CANDIDATE":
        return {
            **fallback,
            "reason": "SCOPE_" + decision["status"],
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }
    try:
        with httpx.Client(
            timeout=httpx.Timeout(1.5, connect=0.3),
            transport=transport,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            with client.stream(
                "POST",
                settings.ranker_url.rstrip("/") + "/rank",
                headers={"Authorization": "Bearer " + settings.ranker_token.get_secret_value()},
                json={"text": text, "content_id": content_id},
            ) as response:
                response.raise_for_status()
                raw = bytearray()
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw) > 65536:
                        raise ValueError("response too large")
                import json

                data = json.loads(raw)
        required = {"mode", "model_version", "checkpoint_sha256", "content_id", "scores", "threshold"}
        if not required <= set(data) or set(data) - required - {"catalog_id", "catalog_sha256"}:
            raise ValueError("unknown model schema")
        if (
            data.get("catalog_id") != settings.model_catalog_id
            or data.get("catalog_sha256") != settings.model_catalog_hash
        ):
            raise ValueError("catalog mismatch")
        if data["mode"] not in {"TRAINED", "EXPERIMENTAL_TRAINED"}:
            raise ValueError("mode")
        if data["mode"] == "EXPERIMENTAL_TRAINED" and settings.mode != "synthetic":
            raise ValueError("experimental production")
        if (
            data["content_id"] != content_id
            or data["model_version"] != settings.model_version
            or data["checkpoint_sha256"] != settings.model_checkpoint_hash
        ):
            raise ValueError("model mismatch")
        scores = data["scores"]
        threshold = data["threshold"]
        if not isinstance(scores, dict) or set(scores) != set(concepts):
            raise ValueError("concept vocabulary mismatch")
        if type(threshold) not in {int, float} or not math.isfinite(threshold) or not 0 <= threshold <= 1:
            raise ValueError("threshold")
        for value in scores.values():
            if type(value) not in {int, float} or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError("scores")
        ranked = sorted(scores, key=lambda c: (-scores[c], c))[:3]
        items = [
            {"concept_id": cid, "score": scores[cid], "description": concepts[cid]}
            for cid in ranked
            if scores[cid] >= threshold
        ]
        return {
            "mode": data["mode"],
            "items": items,
            "reason": None if items else "ABSTAINED",
            "model_version": data["model_version"],
            "checkpoint_sha256": data["checkpoint_sha256"],
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        return {
            **fallback,
            "reason": "MODEL_TIMEOUT_OR_INVALID",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }
