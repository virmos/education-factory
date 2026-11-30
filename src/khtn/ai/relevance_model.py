"""Locally loaded multilingual cross-encoder; no remote code or pickle weights."""
from pathlib import Path
import hashlib,json
import torch
from torch import nn
from transformers import AutoModel,AutoTokenizer
from safetensors.torch import load_file,save_file


def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def checkpoint_hash(path):
    files={str(p.relative_to(path)):file_hash(p) for p in sorted(Path(path).rglob('*')) if p.is_file() and '.cache' not in p.parts and p.name!='manifest.json'}
    return hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest(),files


class RelevanceModel(nn.Module):
    def __init__(self,base_path):
        super().__init__()
        self.tokenizer=AutoTokenizer.from_pretrained(str(base_path),local_files_only=True,trust_remote_code=False)
        self.encoder=AutoModel.from_pretrained(str(base_path),local_files_only=True,trust_remote_code=False,use_safetensors=True)
        self.head=nn.Linear(self.encoder.config.hidden_size,1)
        self.max_length=128

    def encode(self,texts,paired=None):
        tokens=self.tokenizer(texts,text_pair=paired,padding=True,truncation=True,max_length=self.max_length,return_tensors='pt')
        device=next(self.parameters()).device
        tokens={key:value.to(device) for key,value in tokens.items()}
        output=self.encoder(**tokens).last_hidden_state
        mask=tokens['attention_mask'].unsqueeze(-1)
        return (output*mask).sum(1)/mask.sum(1).clamp(min=1)

    def forward(self,texts,descriptions):
        return self.head(self.encode(texts,descriptions)).squeeze(-1)

    def trainable_tail(self,layers=2):
        for p in self.encoder.parameters():p.requires_grad=False
        for layer in self.encoder.encoder.layer[-layers:]:
            for p in layer.parameters():p.requires_grad=True
        for p in self.head.parameters():p.requires_grad=True

    @torch.inference_mode()
    def score(self,text,concepts):
        self.eval();ids=sorted(concepts)
        scores=torch.sigmoid(self([text]*len(ids),[concepts[x] for x in ids])).tolist()
        return dict(zip(ids,scores))

    @torch.inference_mode()
    def baseline(self,text,concepts):
        self.eval();ids=sorted(concepts);vectors=self.encode([text]+[concepts[c] for c in ids]);vectors=nn.functional.normalize(vectors,dim=1)
        return dict(zip(ids,(vectors[1:]@vectors[0]).tolist()))

    def save(self,path):
        path=Path(path);path.mkdir(parents=True,exist_ok=False)
        self.encoder.save_pretrained(path,safe_serialization=True);self.tokenizer.save_pretrained(path)
        save_file({k:v.detach().cpu().contiguous() for k,v in self.head.state_dict().items()},str(path/'relevance_head.safetensors'))

    @classmethod
    def load(cls,path):
        model=cls(path);model.head.load_state_dict(load_file(str(Path(path)/'relevance_head.safetensors')));model.eval();return model
