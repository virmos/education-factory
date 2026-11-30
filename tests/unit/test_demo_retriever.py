import pytest
from khtn.ai.demo_retrieval import DemoRetriever
from khtn.domain.errors import DomainError


def test_busy_model_does_not_queue_more_inference():
    retriever = DemoRetriever()
    retriever.lock.acquire()
    try:
        with pytest.raises(DomainError) as exc:
            retriever.search("câu hỏi thử nghiệm")
        assert exc.value.code == "MODEL_BUSY"
        assert retriever.lock.locked()
    finally:
        retriever.lock.release()


def test_live_rankings_share_scores_and_reuse_indexes(monkeypatch, tmp_path):
    import json
    from khtn.ai import demo_retrieval
    from ml import embedding_retriever
    corpus=tmp_path/'demo/algorithms/corpus.json'
    corpus.parent.mkdir(parents=True)
    corpus.write_text(json.dumps({'documents':[{'id':'a','title':'Áp suất','text':'áp suất'},{'id':'b','title':'Thể tích','text':'thể tích'}]}))
    model=tmp_path/'.local/models/multilingual-e5-small'
    model.mkdir(parents=True);(model/'model.safetensors').write_bytes(b'unit fixture')
    built=[]
    class Encoder:
        def __init__(self,*args,**kwargs):
            import torch
            built.append(self)
            self.ids=['a','b']
            self.concept_vectors=[torch.tensor([[1.,0.]]),torch.tensor([[0.,1.]])]
        def encode(self,texts,query):
            import torch
            return torch.tensor([[.1,.9]])
    monkeypatch.setattr(demo_retrieval,'ROOT',tmp_path)
    monkeypatch.setattr(embedding_retriever,'EmbeddingRetriever',Encoder)
    retriever=DemoRetriever()
    first=retriever.search('áp suất');index=retriever.lexical_index
    second=retriever.search('thể tích')
    assert first['rankings']['lexical'][0]=='a' and first['rankings']['neural'][0]=='b'
    assert first['items']==[next(x for x in first['candidates'] if x['id']==cid) for cid in first['rankings']['combined'][:3]]
    assert first['cold_start'] and not second['cold_start'] and len(built)==1
    assert retriever.lexical_index is index
    assert first['answer'] is None and first['requires_review']
    empty=retriever.search('zzzzzz')
    assert not empty['lexical_has_matches']
    assert all(x['lexical']==0 for x in empty['candidates'])
    corpus.write_text(corpus.read_text()+'\n')
    assert retriever.search('áp suất')['cold_start'] and len(built)==2
    assert retriever.lexical_index is not index
