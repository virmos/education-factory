"""Admission of operator-verified curriculum review records; no generated approvals."""
from datetime import datetime,timezone
import hashlib,json
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,AwareDatetime,StrictBool,ValidationError
from .errors import require,DomainError


class Proof(BaseModel):
    model_config=ConfigDict(extra='forbid')
    path:str=Field(min_length=1,max_length=500)
    sha256:str=Field(pattern='^[a-f0-9]{64}$')


class Review(BaseModel):
    model_config=ConfigDict(extra='forbid')
    reviewer_id:str=Field(min_length=1,max_length=100)
    role:Literal['SUBJECT','MATHEMATICAL_SCIENTIFIC_VIETNAMESE']
    decision:Literal['APPROVE']
    synthetic:StrictBool
    content_sha256:str=Field(pattern='^[a-f0-9]{64}$')
    covered_ids:list[str]=Field(min_length=1)
    reviewed_at:AwareDatetime
    expires_at:AwareDatetime
    review_evidence:Proof
    authority_evidence:Proof
    rights_evidence:Proof


def digest(content):
    return hashlib.sha256(json.dumps(content,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def coverage(content):
    return {*(f'concept:{n["id"]}' for n in content['concepts']),
            *(f'edge:{e["id"]}' for e in content['edges']),
            *(f'template:{t["id"]}' for t in content['templates']),
            f'assessment:{content["assessment"]["id"]}'}


def validate_attestations(content,records,now=None):
    try:reviews=[Review.model_validate(r) for r in records]
    except (ValidationError,TypeError):raise DomainError('CONTENT_REVIEW_REQUIRED','Hồ sơ duyệt nội dung chưa hợp lệ.',409) from None
    now=now or datetime.now(timezone.utc)
    require(len(reviews)==2 and len({r.reviewer_id for r in reviews})==2 and
            {r.role for r in reviews}=={'SUBJECT','MATHEMATICAL_SCIENTIFIC_VIETNAMESE'},
            'CONTENT_REVIEW_REQUIRED','Cần hai người duyệt độc lập, đủ chuyên môn.',409)
    for review in reviews:
        require(not review.synthetic and review.content_sha256==digest(content) and
                set(review.covered_ids)==coverage(content) and len(review.covered_ids)==len(set(review.covered_ids)) and
                review.reviewed_at<=now<review.expires_at,
                'CONTENT_REVIEW_REQUIRED','Hồ sơ duyệt hết hạn, hư cấu hoặc không khớp bản nội dung.',409)
    require(reviews[0].review_evidence.sha256!=reviews[1].review_evidence.sha256,
            'CONTENT_REVIEW_REQUIRED','Hai hồ sơ đánh giá phải được ghi riêng.',409)
    return [r.model_dump(mode='json') for r in reviews]


def verify_files(content,records,registry,evidence_root):
    """Operator checks file identities and authorization; hashes do not prove truthful review."""
    reviews=validate_attestations(content,records)
    root=evidence_root.resolve(strict=True)
    for review in reviews:
        known=registry.get('reviewers',{}).get(review['reviewer_id'],{})
        require(known.get('active') is True and review['role'] in known.get('roles',[]) and
                known.get('authority_sha256')==review['authority_evidence']['sha256'],
                'CONTENT_REVIEW_AUTHORITY','Người duyệt chưa được đăng ký đủ thẩm quyền.',409)
        for field in ['review_evidence','authority_evidence','rights_evidence']:
            proof=review[field]
            try:
                path=(root/proof['path']).resolve(strict=True)
                valid=path.is_relative_to(root) and path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==proof['sha256']
            except (OSError,ValueError):valid=False
            require(valid,'CONTENT_REVIEW_ARTIFACT','Tài liệu duyệt/quyền sử dụng bị thiếu hoặc thay đổi.',409)
    return reviews
