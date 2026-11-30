# So sánh ba cách tìm trên cùng câu hỏi

The local live retrieval experiment now exposes keyword search (BM25), neural
similarity (E5) and their combined ranking (equal-weight RRF, k=60). The interface
switches among the top three documents from these rankings without rerunning
inference. It clears the previously confirmed quotation when switching, and each
new confirmation quotes the exact source selected in that mode.

The additive response fields are `candidates` (the bounded demo corpus with
lexical/cosine/fusion scores), `rankings` (complete ordered IDs for the three
methods), `lexical_ms`, `fusion_ms` and `lexical_has_matches`. Existing `items`
remain the combined top three. Source and model hashes still identify the run.
Timing fields measure separate server operations, not teacher-time savings or
model accuracy. The overall timer includes cold initialization when applicable.

BM25's inverted index is cached alongside the encoder until the corpus hash
changes. The existing nonblocking inference lock bounds concurrent work. A warm
request scores its query against the cached index instead of rebuilding corpus
statistics. Zero lexical matches are disclosed; equal scores receive equal RRF
ranks even though display order is deterministic. No result is automatically
accepted, and no student record is changed.

The E20 browser switches all modes, checks exact source IDs and quotations,
asserts no extra inference call, checks confirmation reset, and independently
checks RRF from observed competition ranks. Unit controls verify corpus-change
invalidation and warm reuse. This small synthetic corpus is an algorithm
explanation, not an independent measure of curriculum accuracy or superiority.
