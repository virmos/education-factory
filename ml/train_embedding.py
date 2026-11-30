"""Experimental supervised E5 dual-encoder adaptation.

The encoder is trained against the complete concept catalog rather than a
pair-expanded binary classifier.  Positive observations use a multi-positive
softmax contrastive loss; no-match observations apply a cosine ceiling.  The
checkpoint remains compatible with :class:`ml.embedding_retriever.EmbeddingRetriever`.

This runner is intentionally development-only.  It refuses sealed records and
marks generated or unreviewed data as ineligible for promotion in every
manifest it writes.
"""

import argparse
import json
import platform
import random
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from transformers import AutoModel, AutoTokenizer

from khtn.ai.relevance_model import checkpoint_hash, file_hash
from ml.data_contract import validate_dataset
from ml.objectives import observation_contrastive_loss
from ml.release_controls import verify_training_handoff
from ml.training_admission import dataset_admission, published_content_admission


class E5ContrastiveEncoder(nn.Module):
    """E5 encoder with the query/passage recipe and masked mean pooling."""

    def __init__(self, base_path):
        super().__init__()
        base_path = str(base_path)
        self.tokenizer = AutoTokenizer.from_pretrained(
            base_path, local_files_only=True, trust_remote_code=False
        )
        self.encoder = AutoModel.from_pretrained(
            base_path, local_files_only=True, trust_remote_code=False, use_safetensors=True
        )
        self.max_length = 512

    def trainable_tail(self, layers=2):
        if layers < 1 or layers > len(self.encoder.encoder.layer):
            raise ValueError("Tail layer count is outside the encoder")
        for parameter in self.encoder.parameters():
            parameter.requires_grad = False
        for layer in self.encoder.encoder.layer[-layers:]:
            for parameter in layer.parameters():
                parameter.requires_grad = True

    def encode(self, texts, *, query):
        if not texts or any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("Nonempty text required")
        prefix = "query: " if query else "passage: "
        tokens = self.tokenizer(
            [prefix + text for text in texts],
            padding=True,
            truncation=True,
            max_length=self.max_length,
            return_tensors="pt",
        )
        device = next(self.parameters()).device
        tokens = {key: value.to(device) for key, value in tokens.items()}
        output = self.encoder(**tokens).last_hidden_state
        mask = tokens["attention_mask"].unsqueeze(-1)
        pooled = (output * mask).sum(1) / mask.sum(1).clamp(min=1)
        return F.normalize(pooled, dim=1)

    def save(self, path):
        path = Path(path)
        path.mkdir(parents=True, exist_ok=False)
        self.encoder.save_pretrained(path, safe_serialization=True)
        self.tokenizer.save_pretrained(path)


def _device(requested):
    device = torch.device(requested)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA requested but unavailable on this host")
    if device.type == "mps" and not torch.backends.mps.is_available():
        raise ValueError("MPS requested but unavailable on this host")
    return device


def _load_rows(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if not rows:
        raise ValueError("Training input is empty")
    if any(row.get("split") in {"test", "sealed_test", "challenge", "calibration"} for row in rows):
        raise ValueError("Training input must contain only train/development records; keep sealed data separate")
    return rows


def _catalog_similarity(model, queries, concepts, ids):
    """Score each query against one or more prototypes per concept.

    The inference retriever uses max-pooling over concept prototypes.  Keeping
    the same aggregation during adaptation prevents a catalog with several
    source excerpts from changing the training/inference contract.
    """
    flattened = [text for concept_id in ids for text in (
        [concepts[concept_id]] if isinstance(concepts[concept_id], str)
        else list(concepts[concept_id])
    )]
    if not flattened or any(not isinstance(text, str) or not text.strip() for text in flattened):
        raise ValueError("Every concept needs one or more nonempty prototype texts")
    encoded = model.encode(flattened, query=False)
    similarities = queries @ encoded.T
    columns = []
    offset = 0
    for concept_id in ids:
        count = 1 if isinstance(concepts[concept_id], str) else len(concepts[concept_id])
        columns.append(similarities[:, offset:offset + count].max(dim=1).values)
        offset += count
    return torch.stack(columns, dim=1)


def _limit_catalog(concepts, maximum):
    """Keep a deterministic compact training view of a multi-prototype catalog."""
    if maximum is None:
        return concepts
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
            # Preserve the first base field and the final source excerpt.  The
            # full catalog remains in the manifest and serving path.
            limited[concept_id] = values[: maximum - 1] + [values[-1]]
    return limited


def _batch_loss(
    model,
    batch,
    concepts,
    device,
    *,
    temperature,
    no_match_margin,
    no_match_weight,
    hard_negative_margin,
    hard_negative_weight,
):
    ids = sorted(concepts)
    queries = model.encode([row.text for row in batch], query=True)
    similarities = _catalog_similarity(model, queries, concepts, ids)
    labels = torch.tensor(
        [[row.labels[concept_id] for concept_id in ids] for row in batch],
        dtype=torch.float32,
        device=device,
    )
    return observation_contrastive_loss(
        similarities,
        labels,
        temperature=temperature,
        no_match_margin=no_match_margin,
        no_match_weight=no_match_weight,
        hard_negative_margin=hard_negative_margin,
        hard_negative_weight=hard_negative_weight,
    )


def run(args):
    device = _device(args.device)
    if device.type == "cpu":
        torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    raw = _load_rows(args.data)
    partition_path = getattr(args, 'partition_manifest', None)
    if not args.experimental and partition_path is None:
        raise ValueError('Reviewed training requires a partition manifest excluding calibration and test')
    partition_sha256 = verify_training_handoff(raw, partition_path) if partition_path else None
    content = json.loads(args.content.read_text())
    published_content_admission(content, experimental=args.experimental)
    catalog_id = "content-title-description-v1"
    catalog_sha256 = file_hash(args.content)
    if args.catalog:
        catalog = json.loads(args.catalog.read_text())
        if catalog.get("content_id") != content["id"]:
            raise ValueError("Training catalog/content version mismatch")
        concepts = {
            concept_id: item.get("fields", [item["text"]])
            for concept_id, item in catalog.get("prototypes", {}).items()
        }
        if set(concepts) != {item["id"] for item in content["concepts"]}:
            raise ValueError("Training catalog concept vocabulary mismatch")
        catalog_id = catalog["id"]
        catalog_sha256 = file_hash(args.catalog)
    else:
        concepts = {item["id"]: item["title"] + ". " + item["description"] for item in content["concepts"]}
    training_concepts = _limit_catalog(concepts, args.max_prototypes_per_concept)
    rights = json.loads(args.rights.read_text()) if args.rights else {}
    reviewers = json.loads(args.reviewers.read_text()) if args.reviewers else {}
    report, records = validate_dataset(
        raw,
        concepts,
        content["id"],
        rights,
        reviewers,
        experimental=args.experimental,
        generated_cap=args.generated_cap,
        required_splits=("train", "dev"),
    )
    dataset_admission(report, experimental=args.experimental, ignored_codes=("SPLIT_EMPTY",))
    train_records = [record for record in records if record.split == "train"]
    dev_records = [record for record in records if record.split == "dev"]
    if not train_records:
        raise ValueError("No training observations")
    if not args.experimental and not dev_records:
        raise ValueError("Reviewed training requires a development set")

    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "dataset-validation.json").write_text(json.dumps(report, indent=2) + "\n")
    started_at = datetime.now(timezone.utc).isoformat()
    base_sha256, _ = checkpoint_hash(args.base)
    runs = []
    for seed in args.seeds:
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        model = E5ContrastiveEncoder(args.base).to(device)
        model.trainable_tail(args.tail_layers)
        trainable = [parameter for parameter in model.parameters() if parameter.requires_grad]
        optimizer = torch.optim.AdamW(trainable, lr=args.learning_rate, weight_decay=args.weight_decay)
        best = float("inf")
        best_state = None
        curve = []
        rng = random.Random(seed)
        run_started = time.perf_counter()
        for epoch in range(args.epochs):
            order = list(range(len(train_records)))
            rng.shuffle(order)
            model.train()
            training_total = 0.0
            for start in range(0, len(order), args.batch_size):
                batch = [train_records[index] for index in order[start : start + args.batch_size]]
                optimizer.zero_grad(set_to_none=True)
                loss = _batch_loss(
                    model,
                    batch,
                    training_concepts,
                    device,
                    temperature=args.temperature,
                    no_match_margin=args.no_match_margin,
                    no_match_weight=args.no_match_weight,
                    hard_negative_margin=args.hard_negative_margin,
                    hard_negative_weight=args.hard_negative_weight,
                )
                loss.backward()
                torch.nn.utils.clip_grad_norm_(trainable, 1.0)
                optimizer.step()
                training_total += loss.item() * len(batch)
            development_loss = None
            if dev_records:
                model.eval()
                development_total = 0.0
                with torch.inference_mode():
                    for start in range(0, len(dev_records), args.batch_size):
                        batch = dev_records[start : start + args.batch_size]
                        development_total += _batch_loss(
                            model,
                            batch,
                            training_concepts,
                            device,
                            temperature=args.temperature,
                            no_match_margin=args.no_match_margin,
                            no_match_weight=args.no_match_weight,
                            hard_negative_margin=args.hard_negative_margin,
                            hard_negative_weight=args.hard_negative_weight,
                        ).item() * len(batch)
                development_loss = development_total / len(dev_records)
                if development_loss < best:
                    best = development_loss
                    best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
            point = {
                "epoch": epoch + 1,
                "training_objective_loss": training_total / len(train_records),
                "development_objective_loss": development_loss,
            }
            curve.append(point)
            print(json.dumps({"seed": seed, **point}), flush=True)
        if best_state is not None:
            model.load_state_dict(best_state)
        checkpoint_path = args.output / f"seed-{seed}"
        model.save(checkpoint_path)
        checkpoint_sha256, files = checkpoint_hash(checkpoint_path)
        manifest = {
            "schema_version": 1,
            "status": "EXPERIMENTAL_NOT_PROMOTED" if args.experimental else "TRAINED_AWAITING_SEALED_EVALUATION",
            "acceptance_eligible": False,
            "seed": seed,
            "base_checkpoint_sha256": base_sha256,
            "checkpoint_sha256": checkpoint_sha256,
            "files": files,
            "dataset_hash": report["dataset_hash"],
            "data_file_sha256": file_hash(args.data),
            "content_id": content["id"],
            "concepts": concepts,
            "catalog_id": catalog_id,
            "catalog_sha256": catalog_sha256,
            "training_catalog_max_prototypes_per_concept": args.max_prototypes_per_concept,
            "started_at": started_at,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "elapsed_seconds": time.perf_counter() - run_started,
            "learning_curve": curve,
            "train_observations": len(train_records),
            "development_observations": len(dev_records),
            "trainable_parameters": sum(parameter.numel() for parameter in trainable),
            "encoder_tail_layers_adapted": args.tail_layers,
            "selection": "lowest development objective; never reads test labels" if dev_records else "last epoch; no held-out selection or quality claim",
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "learning_rate": args.learning_rate,
            "weight_decay": args.weight_decay,
            "max_length": model.max_length,
            "objective": "supervised_e5_contrastive",
            "batch_unit": "observations",
            "temperature": args.temperature,
            "no_match_margin": args.no_match_margin,
            "no_match_weight": args.no_match_weight,
            "hard_negative_margin": args.hard_negative_margin,
            "hard_negative_weight": args.hard_negative_weight,
            "objective_variant": (
                "positive_vs_hard_negative_margin"
                if args.hard_negative_weight
                else "base_supervised_e5_contrastive"
            ),
            "torch": torch.__version__,
            "python": platform.python_version(),
            "hardware": f"{device.type}; deterministic algorithms; CPU tokenizer",
            "device": str(device),
            "training_code_sha256": file_hash(Path(__file__)),
            "partition_manifest_sha256": partition_sha256,
            "objective_code_sha256": file_hash(Path("ml/objectives.py")),
            "dependencies_sha256": file_hash(Path("uv.lock")),
        }
        (checkpoint_path / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        runs.append(manifest)
        del model, optimizer, best_state
        if device.type == "cuda":
            torch.cuda.empty_cache()
    (args.output / "training-summary.json").write_text(
        json.dumps({"runs": runs, "mvc_acceptance": "UNMET", "experimental": args.experimental}, ensure_ascii=False, indent=2)
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["data", "content", "base", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--max-prototypes-per-concept", type=int)
    parser.add_argument("--rights", type=Path)
    parser.add_argument("--reviewers", type=Path)
    parser.add_argument("--partition-manifest", type=Path)
    parser.add_argument("--experimental", action="store_true")
    parser.add_argument("--generated-cap", type=float, default=0)
    parser.add_argument("--seeds", type=int, nargs="+", default=[17, 29, 43])
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--temperature", type=float, default=0.05)
    parser.add_argument("--no-match-margin", type=float, default=0.25)
    parser.add_argument("--no-match-weight", type=float, default=1.0)
    parser.add_argument("--hard-negative-margin", type=float, default=0.0)
    parser.add_argument("--hard-negative-weight", type=float, default=0.0)
    parser.add_argument("--tail-layers", type=int, default=2)
    parser.add_argument("--device", choices=["cpu", "cuda", "mps"], default="cpu")
    args = parser.parse_args()
    if not 1 <= args.epochs <= 30 or not 1 <= args.batch_size <= 256:
        raise SystemExit("Bounded local epochs/batch required")
    run(args)
