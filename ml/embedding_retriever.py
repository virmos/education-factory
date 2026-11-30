"""Frozen, local-only embedding retrieval with a once-per-catalog concept cache."""
import hashlib
import json
import math
from pathlib import Path
import torch
from torch.nn import functional as F
from transformers import AutoModel, AutoTokenizer


def to_serving_score(score):
    """Map a raw cosine to the bounded ranker response contract.

    E5 retrieval is evaluated in raw cosine space.  The loopback ranker has a
    separate API contract shared with the adapter: every score must be a
    finite number in ``[0, 1]``.  Keeping this transform named and centralized
    prevents a future evaluator or serving path from silently using a
    different score space.
    """
    if not isinstance(score, (int, float)) or not math.isfinite(float(score)):
        raise ValueError("Retrieval score must be finite")
    return max(0.0, min(1.0, float(score)))


class EmbeddingRetriever:
    def __init__(self, path, concepts, *, recipe, device='cpu', aggregation="max"):
        if recipe not in {'minilm', 'e5'} or not concepts or aggregation not in {"max", "mean"}:
            raise ValueError('Explicit supported recipe, aggregation and nonempty catalog required')
        self.recipe = recipe
        self.aggregation = aggregation
        self.device = torch.device(device)
        self.ids = sorted(concepts)
        self.catalog_hash = hashlib.sha256(json.dumps(concepts, sort_keys=True).encode()).hexdigest()
        self.max_length = 512 if recipe == 'e5' else 128
        self.tokenizer = AutoTokenizer.from_pretrained(str(Path(path)), local_files_only=True,
                                                       trust_remote_code=False)
        self.model = AutoModel.from_pretrained(str(Path(path)), local_files_only=True,
                                               trust_remote_code=False, use_safetensors=True).to(self.device)
        self.model.eval()
        self.model.requires_grad_(False)
        self.concept_texts = {
            concept_id: ([value] if isinstance(value, str) else list(value))
            for concept_id, value in concepts.items()
        }
        if any(not values or any(not isinstance(value, str) or not value.strip() for value in values)
               for values in self.concept_texts.values()):
            raise ValueError("Every concept needs one or more nonempty prototype texts")
        flattened = [text for concept_id in self.ids for text in self.concept_texts[concept_id]]
        vectors = self.encode(flattened, query=False)
        self.concept_vectors = []
        offset = 0
        for concept_id in self.ids:
            count = len(self.concept_texts[concept_id])
            self.concept_vectors.append(vectors[offset:offset + count])
            offset += count

    def prepare(self, texts, *, query):
        if not texts or any(not isinstance(t, str) or not t.strip() for t in texts):
            raise ValueError('Nonempty text required')
        prefix = ('query: ' if query else 'passage: ') if self.recipe == 'e5' else ''
        return [prefix + text for text in texts]

    @torch.inference_mode()
    def encode(self, texts, *, query, batch_size=16):
        texts = self.prepare(texts, query=query)
        vectors = []
        for start in range(0, len(texts), batch_size):
            tokens = self.tokenizer(texts[start:start+batch_size], padding=True, truncation=True,
                                    max_length=self.max_length, return_tensors='pt').to(self.device)
            output = self.model(**tokens).last_hidden_state
            mask = tokens['attention_mask'].unsqueeze(-1)
            pooled = (output * mask).sum(1) / mask.sum(1).clamp(min=1)
            vectors.append(F.normalize(pooled, dim=1))
        return torch.cat(vectors)

    @torch.inference_mode()
    def score_many(self, texts):
        queries = self.encode(texts, query=True)
        scores = []
        for query in queries:
            row = []
            for vectors in self.concept_vectors:
                values = query @ vectors.T
                row.append(values.max() if self.aggregation == "max" else values.mean())
            scores.append(torch.stack(row).cpu().tolist())
        return [dict(zip(self.ids, values)) for values in scores]

    def score(self, text):
        return self.score_many([text])[0]
