"""Benchmark one identical ranker batch on CPU, CUDA, or MPS."""

import argparse
import json
import time
from pathlib import Path

import torch

from khtn.ai.relevance_model import RelevanceModel


def sync(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    elif device.type == "mps":
        torch.mps.synchronize()


def main(args):
    requested = "cuda" if args.device == "cuda" else args.device
    if requested == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA is not available in this environment")
    if requested == "mps" and not torch.backends.mps.is_available():
        raise SystemExit("MPS is not available in this environment")
    device = torch.device(requested)
    if device.type == "cpu":
        torch.set_num_threads(2)
    rows = [json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    content = json.loads(args.content.read_text())
    concepts = {item["id"]: item["title"] + ". " + item["description"] for item in content["concepts"]}
    pairs = [{"text": row["text"], "description": concepts[cid], "label": row["labels"][cid]} for row in rows for cid in sorted(concepts)]
    pairs = pairs[: args.batch_size]
    model = RelevanceModel(args.base).to(device)
    model.trainable_tail(2)
    optimizer = torch.optim.AdamW([parameter for parameter in model.parameters() if parameter.requires_grad], lr=2e-5)
    labels = torch.tensor([pair["label"] for pair in pairs], dtype=torch.float32, device=device)
    texts = [pair["text"] for pair in pairs]
    descriptions = [pair["description"] for pair in pairs]
    for _ in range(args.warmup):
        optimizer.zero_grad(set_to_none=True)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(model(texts, descriptions), labels)
        loss.backward()
        optimizer.step()
    sync(device)
    start = time.perf_counter()
    for _ in range(args.iterations):
        optimizer.zero_grad(set_to_none=True)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(model(texts, descriptions), labels)
        loss.backward()
        optimizer.step()
    sync(device)
    elapsed = time.perf_counter() - start
    result = {"device": str(device), "torch": torch.__version__, "batch_size": len(pairs), "iterations": args.iterations, "seconds": elapsed, "seconds_per_step": elapsed / args.iterations, "last_loss": float(loss.detach().cpu())}
    if device.type == "cuda":
        result.update({"gpu": torch.cuda.get_device_name(device), "cuda_runtime": torch.version.cuda, "max_memory_allocated_bytes": torch.cuda.max_memory_allocated(device), "memory_allocated_bytes": torch.cuda.memory_allocated(device)})
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=["cpu", "cuda", "mps"], required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--iterations", type=int, default=3)
    main(parser.parse_args())
