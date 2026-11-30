"""Corpus-fitted PCA for a small explanatory map, never a retrieval score."""


class EmbeddingProjection:
    def __init__(self, ids, vectors):
        import torch
        matrix = vectors.detach().to(device='cpu', dtype=torch.float64)
        if matrix.ndim != 2 or len(ids) != len(matrix) or len(ids) < 2 or matrix.shape[1] < 2 or not torch.isfinite(matrix).all():
            raise ValueError('At least two finite document vectors with matching IDs required')
        self.ids = list(ids)
        self.dimensions = matrix.shape[1]
        self.mean = matrix.mean(dim=0)
        centered = matrix - self.mean
        _, singular, vt = torch.linalg.svd(centered, full_matrices=False)
        self.basis = vt[:2].T.contiguous()
        # Resolve arbitrary SVD signs so the fixed corpus axes remain repeatable.
        for column in range(2):
            pivot = self.basis[:, column].abs().argmax()
            if self.basis[pivot, column] < 0:
                self.basis[:, column] *= -1
        energy = singular.square()
        total = energy.sum().item()
        self.variance_retained = float(energy[:2].sum().item() / total) if total > 1e-20 else 0.0
        self.informative = total > 1e-20
        self.points = centered @ self.basis

    def project(self, query):
        import torch
        vector = query.detach().to(device='cpu', dtype=torch.float64)
        if vector.shape != self.mean.shape or not torch.isfinite(vector).all():
            raise ValueError('Finite query vector of the same dimension required')
        xy = (vector - self.mean) @ self.basis
        return {
            'method': 'PCA_CORPUS_ONLY',
            'dimensions': self.dimensions,
            'variance_retained': self.variance_retained,
            'informative': self.informative,
            'documents': [{'id': cid, 'x': float(point[0]), 'y': float(point[1])} for cid, point in zip(self.ids, self.points)],
            'query': {'x': float(xy[0]), 'y': float(xy[1])},
        }
