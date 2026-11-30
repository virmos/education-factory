import pytest
import torch
from khtn.ai.embedding_projection import EmbeddingProjection


def test_planar_projection_preserves_distances_and_query_does_not_refit():
    vectors=torch.tensor([[1.,0.,3.],[-1.,0.,3.],[0.,2.,3.],[0.,-2.,3.]])
    projection=EmbeddingProjection(['a','b','c','d'],vectors)
    first=projection.project(vectors[0])
    second=projection.project(torch.tensor([9.,7.,3.]))
    assert first['documents']==second['documents']
    assert first['variance_retained']==pytest.approx(1.)
    assert first['query']['x']==pytest.approx(first['documents'][0]['x'])
    assert first['query']['y']==pytest.approx(first['documents'][0]['y'])
    points=torch.tensor([[p['x'],p['y']] for p in first['documents']])
    assert torch.allclose(torch.cdist(points,points),torch.cdist(vectors,vectors),atol=1e-5)
    assert first['dimensions']==3 and first['method']=='PCA_CORPUS_ONLY'


def test_projection_reports_lost_dimensions_and_identical_corpus():
    points=torch.cat([torch.eye(3),-torch.eye(3)])
    p=EmbeddingProjection(list('abcdef'),points).project(torch.zeros(3))
    assert p['variance_retained']==pytest.approx(2/3)
    same=EmbeddingProjection(['a','b'],torch.ones(2,3)).project(torch.ones(3))
    assert not same['informative'] and same['variance_retained']==0
    assert same['documents'][0]['x']==0 and same['documents'][0]['y']==0


def test_projection_rejects_invalid_vectors():
    with pytest.raises(ValueError):EmbeddingProjection(['a','b'],torch.tensor([[1.,float('nan')],[2.,3.]]))
    p=EmbeddingProjection(['a','b'],torch.eye(2))
    with pytest.raises(ValueError):p.project(torch.ones(3))
    with pytest.raises(ValueError):p.project(torch.tensor([float('inf'),0.]))
