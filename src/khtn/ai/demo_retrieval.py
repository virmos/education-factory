"""Bounded local-only neural retrieval. No query/result persistence or generated claims."""

import hashlib
import json
import threading
import time
from khtn.config import ROOT
from khtn.domain.errors import require


class DemoRetriever:
    def __init__(self):
        self.lock = threading.Lock()
        self.encoder = None
        self.lexical_index = None
        self.projection = None
        self.model_hash = None
        self.corpus_hash = None

    def search(self, text):
        require(
            self.lock.acquire(blocking=False),
            "MODEL_BUSY",
            "Mô hình đang xử lý một câu khác. Vui lòng thử lại sau.",
            503,
        )
        try:
            started = time.perf_counter()
            from ml.embedding_retriever import EmbeddingRetriever
            from ml.retrieval import BM25, reciprocal_rank_fusion
            import torch

            raw = (ROOT / "demo/algorithms/corpus.json").read_bytes()
            corpus_hash = hashlib.sha256(raw).hexdigest()
            corpus = json.loads(raw)
            documents = {d["id"]: d["title"] + ". " + d["text"] for d in corpus["documents"]}
            cold = self.encoder is None or self.corpus_hash != corpus_hash
            if cold:
                model_path = ROOT / ".local/models/multilingual-e5-small"
                require(
                    (model_path / "model.safetensors").is_file(),
                    "MODEL_UNAVAILABLE",
                    "Chưa có mô hình cục bộ để chạy thử.",
                    503,
                )
                torch.set_num_threads(2)
                encoder = EmbeddingRetriever(model_path, documents, recipe="e5", device="cpu")
                hashes = {
                    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted(model_path.iterdir())
                    if p.is_file()
                }
                self.model_hash = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
                self.encoder, self.corpus_hash = encoder, corpus_hash
                self.lexical_index = BM25(documents)
                from .embedding_projection import EmbeddingProjection
                self.document_vectors = torch.cat(encoder.concept_vectors)
                self.projection = EmbeddingProjection(encoder.ids, self.document_vectors)
            inference_start = time.perf_counter()
            query_vector = self.encoder.encode([text], query=True)[0]
            dense = dict(zip(self.encoder.ids, (query_vector @ self.document_vectors.T).cpu().tolist()))
            neural_ms = (time.perf_counter() - inference_start) * 1000
            lexical_start = time.perf_counter()
            lexical = self.lexical_index.score(text)
            lexical_ms = (time.perf_counter() - lexical_start) * 1000
            fusion_start = time.perf_counter()
            fused = reciprocal_rank_fusion(lexical, dense)
            fusion_ms = (time.perf_counter() - fusion_start) * 1000
            rankings = {name: sorted(scores, key=lambda cid: (-scores[cid], cid))
                        for name, scores in [('lexical', lexical), ('neural', dense), ('combined', fused)]}
            ranks = rankings['combined'][:3]
            by_id = {d["id"]: d for d in corpus["documents"]}
            return {
                "mode": "LIVE_EXPERIMENTAL",
                "answer": None,
                "requires_review": True,
                "notice": "Đây là các đoạn gần với câu hỏi theo mô hình, chưa xác nhận chúng trả lời đúng. Nếu không phù hợp, chọn không dùng gợi ý.",
                "items": [
                    dict(by_id[cid], lexical=lexical[cid], cosine=dense[cid], fusion=fused[cid])
                    for cid in ranks
                ],
                "embedding_map": self.projection.project(query_vector),
                "rankings": rankings,
                "candidates": [dict(by_id[cid], lexical=lexical[cid], cosine=dense[cid], fusion=fused[cid]) for cid in by_id],
                "lexical_ms": round(lexical_ms, 3),
                "fusion_ms": round(fusion_ms, 3),
                "lexical_has_matches": any(value > 0 for value in lexical.values()),
                "model": "multilingual-e5-small",
                "model_sha256": self.model_hash,
                "corpus_sha256": corpus_hash,
                "cold_start": cold,
                "neural_ms": round(neural_ms, 2),
                "total_ms": round((time.perf_counter() - started) * 1000, 2),
            }
        except (ImportError, OSError):
            require(False, "MODEL_UNAVAILABLE", "Không thể tải mô hình cục bộ. Vui lòng thử lại sau.", 503)
        finally:
            self.lock.release()
