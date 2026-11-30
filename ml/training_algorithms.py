from __future__ import annotations

import hashlib
import json
import resource
import time

import torch
from torch import nn
from torch.nn import functional as F

from ml.objectives import observation_contrastive_loss

TASKS = ("RETRIEVAL_ANY_POSITIVE", "COMPLETE_TAGGING")
TASK_LOSSES = {
    "RETRIEVAL_ANY_POSITIVE": "any_positive_softmax",
    "COMPLETE_TAGGING": "complete_label_softmax",
}
CATALOG_VIEW_VERSION = "catalog-view-v2"
CHECKPOINT_RULE_VERSION = "preregistered-checkpoint-rule-v1"
CALIBRATION_REFIT_VERSION = "calibration-refit-v1"
GRADIENT_CACHE_VERSION = "two-pass-gradient-cache-v1"


def catalog_hash(concepts):
    canonical = {
        concept_id: (value if isinstance(value, str) else list(value))
        for concept_id, value in sorted(concepts.items())
    }
    return hashlib.sha256(
        json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


def limit_catalog(concepts, maximum):
    if maximum is None:
        return {concept_id: (value if isinstance(value, str) else list(value)) for concept_id, value in concepts.items()}
    if maximum < 1:
        raise ValueError("maximum prototypes per concept must be positive")
    limited = {}
    for concept_id, value in concepts.items():
        if isinstance(value, str):
            limited[concept_id] = value
            continue
        values = list(value)
        if len(values) <= maximum:
            limited[concept_id] = values
        elif maximum == 1:
            limited[concept_id] = [values[0]]
        else:
            limited[concept_id] = values[: maximum - 1] + [values[-1]]
    return limited


def resolve_catalog_views(concepts, max_prototypes_per_concept):
    training = limit_catalog(concepts, max_prototypes_per_concept)
    serving = {
        concept_id: (value if isinstance(value, str) else list(value))
        for concept_id, value in concepts.items()
    }
    return {
        "version": CATALOG_VIEW_VERSION,
        "training_catalog": training,
        "serving_catalog": serving,
        "training_catalog_hash": catalog_hash(training),
        "serving_catalog_hash": catalog_hash(serving),
        "max_prototypes_per_concept": max_prototypes_per_concept,
    }


def selection_catalog_view(views):
    return views["serving_catalog"]


def selection_catalog_hash(views):
    return views["serving_catalog_hash"]


def declared_task(task, loss):
    if task not in TASKS:
        raise ValueError("Declared task is unsupported")
    if TASK_LOSSES[task] != loss:
        raise ValueError("Declared loss does not match the declared task")
    return {"task": task, "loss": loss, "agreement": True}


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and torch.isfinite(torch.tensor(float(value)))


def select_checkpoint(epochs, *, task, oos_max, coverage_min, baseline=None):
    if task not in TASKS:
        raise ValueError("Declared task is unsupported")
    if not 0 <= oos_max < 1 or not 0 <= coverage_min <= 1:
        raise ValueError("OOS/coverage constraints are outside [0,1]")
    metric_key = "mrr" if task == "RETRIEVAL_ANY_POSITIVE" else "macro_f1"
    eligible = []
    for item in epochs:
        metric = item.get(metric_key)
        if not _finite(metric) or not _finite(item.get("oos")) or not _finite(item.get("coverage")):
            continue
        if item["oos"] > oos_max or item["coverage"] < coverage_min:
            continue
        eligible.append(item)
    if not eligible:
        return {
            "version": CHECKPOINT_RULE_VERSION,
            "status": "RETAIN_BASELINE",
            "task": task,
            "metric": metric_key,
            "selected_epoch": None,
            "selected": baseline,
        }
    best = max(
        eligible,
        key=lambda item: (
            item[metric_key],
            -float(item.get("measured_cost", 0.0)),
            -int(item["epoch"]),
        ),
    )
    return {
        "version": CHECKPOINT_RULE_VERSION,
        "status": "SELECTED",
        "task": task,
        "metric": metric_key,
        "selected_epoch": int(best["epoch"]),
        "selected_metric": float(best[metric_key]),
        "constraints": {"oos_max": oos_max, "coverage_min": coverage_min},
        "curve": [
            {"epoch": item["epoch"], metric_key: item.get(metric_key), "oos": item.get("oos"),
             "coverage": item.get("coverage"), "measured_cost": item.get("measured_cost")}
            for item in epochs
        ],
    }


def refit_calibration(selection, calibration_points, fit):
    if selection.get("selected_epoch") is None:
        raise ValueError("No selected checkpoint to calibrate")
    if not calibration_points:
        raise ValueError("Calibration fit requires CALIBRATION points")
    policy = fit(calibration_points)
    return {
        "version": CALIBRATION_REFIT_VERSION,
        "source_split": "CALIBRATION",
        "selection_policy_discarded": True,
        "selection_epoch": selection["selected_epoch"],
        "policy": policy,
    }


def complete_label_loss(scores, labels, *, temperature=0.05, oos_weight=1.0, oos_margin=0.25):
    if scores.ndim != 2 or scores.shape != labels.shape or not scores.numel():
        raise ValueError("Expected nonempty observation-by-concept tensors")
    if not torch.isfinite(scores).all() or not ((labels == 0) | (labels == 1)).all():
        raise ValueError("Finite scores and binary labels required")
    if temperature <= 0 or oos_weight < 0:
        raise ValueError("Positive temperature and nonnegative OOS weight required")
    scaled = scores / temperature
    losses = []
    for index, target in enumerate(labels):
        positive = target == 1
        if positive.any():
            log_probability = F.log_softmax(scaled[index], dim=0)
            losses.append(-log_probability[positive].mean())
        else:
            losses.append(oos_weight * F.softplus(scores[index].max() - oos_margin))
    return torch.stack(losses).mean()


class CatalogEncoder(nn.Module):
    def __init__(self, input_dim, output_dim, dropout=0.0):
        super().__init__()
        self.query_projection = nn.Linear(input_dim, output_dim)
        self.passage_projection = nn.Linear(input_dim, output_dim)
        self.dropout = nn.Dropout(dropout)

    def encode(self, features, *, query):
        projection = self.query_projection if query else self.passage_projection
        return self.dropout(projection(features))


def catalog_scores(query_embeddings, prototype_embeddings, prototype_groups):
    if query_embeddings.ndim != 2 or prototype_embeddings.ndim != 2:
        raise ValueError("Embeddings must be matrices")
    columns = []
    winning = []
    for group in prototype_groups:
        if not group:
            raise ValueError("Every concept needs at least one prototype")
        vectors = prototype_embeddings[group]
        similarities = query_embeddings @ vectors.T
        values, indices = similarities.max(dim=1)
        columns.append(values)
        winning.append(torch.tensor(group, device=query_embeddings.device)[indices])
    return torch.stack(columns, dim=1), torch.stack(winning, dim=1)


def chunked_catalog_scores(query_embeddings, prototype_embeddings, prototype_groups, *, chunk):
    if chunk < 1:
        raise ValueError("Chunk size must be positive")
    pieces = []
    for start in range(0, query_embeddings.shape[0], chunk):
        values, _ = catalog_scores(
            query_embeddings[start:start + chunk], prototype_embeddings, prototype_groups
        )
        pieces.append(values)
    return torch.cat(pieces)


def peak_allocated_bytes():
    if torch.cuda.is_available():
        return int(torch.cuda.max_memory_allocated())
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024


def _encode_chunks(encoder, features, *, query, chunk):
    pieces = []
    states = []
    for start in range(0, features.shape[0], chunk):
        states.append(torch.get_rng_state())
        with torch.no_grad():
            encoded = encoder.encode(features[start:start + chunk], query=query)
            pieces.append(F.normalize(encoded, dim=1))
    return pieces, states


def _scores_from_leaves(query_leaf, prototype_leaf, prototype_groups, temperature, no_match_margin, no_match_weight):
    scores, _ = catalog_scores(query_leaf, prototype_leaf, prototype_groups)
    return scores


def gradient_cache_microbatch(
    encoder,
    query_features,
    prototype_features,
    prototype_groups,
    labels,
    *,
    query_chunk,
    prototype_chunk,
    temperature=0.05,
    no_match_margin=0.25,
    no_match_weight=1.0,
    detach_prototypes=False,
    optimizer=None,
):
    if query_chunk < 1 or prototype_chunk < 1:
        raise ValueError("Chunk sizes must be positive")
    encoder.train()
    query_pieces, query_states = _encode_chunks(encoder, query_features, query=True, chunk=query_chunk)
    prototype_pieces, prototype_states = _encode_chunks(encoder, prototype_features, query=False, chunk=prototype_chunk)
    query_leaf = torch.cat(query_pieces).detach().requires_grad_(True)
    prototype_stack = torch.cat(prototype_pieces).detach()
    if not detach_prototypes:
        prototype_stack = prototype_stack.requires_grad_(True)
    scores = _scores_from_leaves(query_leaf, prototype_stack, prototype_groups, temperature, no_match_margin, no_match_weight)
    loss = observation_contrastive_loss(
        scores,
        labels,
        temperature=temperature,
        no_match_margin=no_match_margin,
        no_match_weight=no_match_weight,
    )
    loss.backward()
    query_vjp = query_leaf.grad.detach().clone()
    prototype_vjp = prototype_stack.grad.detach().clone() if prototype_stack.grad is not None else None
    encoder.zero_grad(set_to_none=True)
    _replay(encoder, query_features, query=True, states=query_states, vjp=query_vjp, chunk=query_chunk)
    if prototype_vjp is not None:
        _replay(
            encoder,
            prototype_features,
            query=False,
            states=prototype_states,
            vjp=prototype_vjp,
            chunk=prototype_chunk,
        )
    if optimizer is not None:
        optimizer.step()
    parameter_gradients = {
        name: (None if parameter.grad is None else parameter.grad.detach().clone())
        for name, parameter in encoder.named_parameters()
    }
    return {
        "version": GRADIENT_CACHE_VERSION,
        "loss": float(loss.detach()),
        "parameter_gradients": parameter_gradients,
        "detached_prototypes": detach_prototypes,
    }


def _replay(encoder, features, *, query, states, vjp, chunk):
    offset = 0
    for index, start in enumerate(range(0, features.shape[0], chunk)):
        torch.set_rng_state(states[index])
        encoded = encoder.encode(features[start:start + chunk], query=query)
        normalized = F.normalize(encoded, dim=1)
        normalized.backward(vjp[offset:offset + normalized.shape[0]])
        offset += normalized.shape[0]


def reference_full_activation(
    encoder,
    query_features,
    prototype_features,
    prototype_groups,
    labels,
    *,
    query_chunk,
    prototype_chunk,
    temperature=0.05,
    no_match_margin=0.25,
    no_match_weight=1.0,
):
    encoder.train()
    query_pieces = []
    for start in range(0, query_features.shape[0], query_chunk):
        encoded = encoder.encode(query_features[start:start + query_chunk], query=True)
        query_pieces.append(F.normalize(encoded, dim=1))
    prototype_pieces = []
    for start in range(0, prototype_features.shape[0], prototype_chunk):
        encoded = encoder.encode(prototype_features[start:start + prototype_chunk], query=False)
        prototype_pieces.append(F.normalize(encoded, dim=1))
    query_leaf = torch.cat(query_pieces)
    prototype_leaf = torch.cat(prototype_pieces)
    scores, _ = catalog_scores(query_leaf, prototype_leaf, prototype_groups)
    loss = observation_contrastive_loss(
        scores,
        labels,
        temperature=temperature,
        no_match_margin=no_match_margin,
        no_match_weight=no_match_weight,
    )
    loss.backward()
    return {
        "loss": float(loss.detach()),
        "parameter_gradients": {
            name: (None if parameter.grad is None else parameter.grad.detach().clone())
            for name, parameter in encoder.named_parameters()
        },
    }


def measure_catalog_scaling(
    encoder,
    query_features,
    prototype_features,
    prototype_groups,
    labels,
    *,
    catalog_sizes,
    query_chunk,
    prototype_chunk,
    temperature=0.05,
):
    measurements = []
    for size in catalog_sizes:
        if size < 1 or size > len(prototype_groups):
            raise ValueError("Catalog size must select an available concept prefix")
        subset_groups = prototype_groups[:size]
        used = sorted({index for group in subset_groups for index in group})
        remap = {index: position for position, index in enumerate(used)}
        subset_prototypes = prototype_features[used]
        remapped_groups = [[remap[index] for index in group] for group in subset_groups]
        subset_labels = labels[:, :size]
        started = time.perf_counter()
        result = gradient_cache_microbatch(
            encoder,
            query_features,
            subset_prototypes,
            remapped_groups,
            subset_labels,
            query_chunk=query_chunk,
            prototype_chunk=prototype_chunk,
            temperature=temperature,
        )
        elapsed = max(time.perf_counter() - started, 1e-12)
        measurements.append(
            {
                "catalog_size": size,
                "prototype_count": len(used),
                "peak_allocated_bytes": peak_allocated_bytes(),
                "elapsed_seconds": elapsed,
                "queries_per_second": float(query_features.shape[0]) / elapsed,
                "loss": result["loss"],
            }
        )
    return {"version": GRADIENT_CACHE_VERSION, "measurements": measurements, "production_cap": None}


def choose_production_cap(measurements, *, memory_budget_bytes):
    if not measurements:
        raise ValueError("A production cap cannot be chosen without measurements")
    if memory_budget_bytes <= 0:
        raise ValueError("Memory budget must be positive")
    within = [item for item in measurements if item["peak_allocated_bytes"] <= memory_budget_bytes]
    if not within:
        raise ValueError("No measured catalog size fits the memory budget")
    chosen = max(within, key=lambda item: item["catalog_size"])
    return {
        "version": GRADIENT_CACHE_VERSION,
        "production_cap": chosen["catalog_size"],
        "peak_allocated_bytes": chosen["peak_allocated_bytes"],
        "memory_budget_bytes": memory_budget_bytes,
    }
