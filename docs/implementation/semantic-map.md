# Bản đồ ngữ nghĩa của lần tìm tài liệu

The live retrieval response adds `embedding_map`. It contains the actual embedding
dimension, corpus-only PCA method, retained variance, an informative flag, and
2D document/query coordinates. No model weights or full query vectors are sent.
The same normalized E5 query vector drives the authoritative cosine scores and
the explanatory projection. The demo uses one vector per corpus document.

The two axes are fitted once from the mean-centered corpus vectors with SVD.
Axes are cached with the corpus encoder, and their arbitrary signs are resolved
consistently. Each query is projected onto those axes; it does not refit them.
Document coordinates therefore remain fixed for a fixed corpus. The SVG applies
one common scale to both axes so projected geometry is not stretched; the common
viewport can zoom to include the current query. PCA does not drive retrieval.

The UI identifies the query in gold and pairs numbered document points with
keyboard-accessible source buttons. Those buttons show the full source and its
original cosine score. Confirmation quotes the exact selected document, clears
any previous quotation, and performs no second inference or student write.
Editing the query destroys the old map along with the old retrieval results.

Two dimensions omit part of the original geometry. The UI explains that apparent
closeness need not reproduce original rankings and reports retained corpus
variance, not accuracy or confidence. Identical corpus vectors produce an
uninformative flag instead of a fabricated useful map. Invalid vectors fail.

E20 tests verify planar distance preservation, projected query identity, fixed
corpus coordinates across queries, 2/3 retention for an isotropic 3D example,
degenerate/nonfinite handling, and real E5 dimension/source interactions in the
browser. This remains a seven-document local synthetic explanation, not a
validated diagnostic or a learned graph of student knowledge.
