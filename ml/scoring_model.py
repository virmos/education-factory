from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path

from khtn.domain.scoring_contract import (
    CONTRADICTED,
    INSUFFICIENT,
    NUMERIC_WITH_UNIT,
    PROVENANCE_MODEL,
    REQUIRES_REVIEW,
    SUPPORTED,
)
from khtn.domain.scoring_quality import (
    TICK_SCALE,
    distinctive_covered,
    canon,
    contradicts_polarity,
    hedged_frame,
    tokens,
    expanded_terms,
    opposite_relation,
    propose_criterion,
    sibling_distinctive,
    snap_fraction,
    subject_covered,
    target_list_components,
)
from khtn.domain.semantic_evaluator import suspicious
from ml.ordinal_calibration import load_ordinal, ordinal_cap, component_ticks

ROOT = Path(__file__).resolve().parents[1]
log = logging.getLogger("khtn.ml.scoring_model")
DEFAULT_MODEL_DIR = ROOT / ".local/models/scoring-nli-v4"
LEGACY_MODEL_DIR = ROOT / ".local/models/scoring-nli-v3"
BASE_MODEL_DIR = ROOT / ".local/models/mDeBERTa-v3-base-mnli-xnli"
DEFAULT_MAX_LENGTH = 256
DEFAULT_CONFIG = {
    "entailment_threshold": 0.4,
    "contradiction_threshold": 0.75,
    "neutral_weight": 0.5,
    "partial_min": 0.25,
    "veto_threshold": 0.75,
    "veto_margin": 0.2,
    "entailment_partial": 0.4,
    "entailment_full": 0.6,
    "upgrade_threshold": 0.6,
    "upgrade_strong": 0.85,
    "override_entailment": 0.9,
    "bidirectional": 1.0,
}
LABELS = ("entailment", "neutral", "contradiction")
CLAUSE = re.compile(r"[^.!?;\n]+[.!?;]?")
CONTENT_CHAR = re.compile(r"[0-9A-Za-zÀ-ỹ]")


def resolve_model_path(explicit=None, settings=None):
    if explicit:
        candidates = [Path(explicit)]
    else:
        configured = ""
        if settings is not None:
            configured = getattr(settings, "assessment_semantic_scoring_model_path", "") or ""
        candidates = [Path(configured)] if configured else [DEFAULT_MODEL_DIR]
    for candidate in candidates:
        if (candidate / "config.json").exists():
            return candidate
    return None


def load_config(model_path):
    config = dict(DEFAULT_CONFIG)
    path = Path(model_path) / "scoring_config.json"
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            loaded = {}
        for key in DEFAULT_CONFIG:
            value = loaded.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                config[key] = float(value)
    return config



def validate_effective_configuration(config):
    """Validate all v2 execution settings without inheriting current defaults."""
    import math
    from ml.ordinal_calibration import DEFAULT_ORDINAL
    def invalid():
        raise ValueError('CONFIG_INVALID: explicit scoring-effective-config-v2 required')
    if not isinstance(config, dict) or config.get('schema_version')!='scoring-effective-config-v2':
        invalid()
    base={'schema_version','mode','seed','device'}
    if (type(config.get('seed')) is not int or not 0<=config['seed']<2**32
            or config.get('device')!='cpu'):
        invalid()
    if config.get('mode')=='deterministic':
        if set(config)!=base:
            invalid()
        return config
    required=base|{'dtype','max_length','truncation','scoring','ordinal'}
    if (set(config)!=required or config.get('mode') not in ('hybrid','pure')
            or config['dtype']!='torch.float32' or config['truncation']!='longest_first'
            or type(config['max_length']) is not int or not 1<=config['max_length']<=512):
        invalid()
    scoring=config['scoring']
    ordinal=config['ordinal']
    if not isinstance(scoring,dict) or set(scoring)!=set(DEFAULT_CONFIG):
        invalid()
    for value in scoring.values():
        if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1:
            invalid()
    if (scoring['bidirectional'] not in (0,1)
            or scoring['entailment_partial']>=scoring['entailment_full']
            or scoring['upgrade_threshold']>scoring['upgrade_strong']):
        invalid()
    if (not isinstance(ordinal,dict) or set(ordinal)!=set(DEFAULT_ORDINAL)
            or ordinal['schema']!='scoring-ordinal-v1' or type(ordinal['enabled']) is not bool):
        invalid()
    for key in ('full_confidence','cap_contradiction'):
        value=ordinal[key]
        if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1:
            invalid()
    return config


def load_effective_configurations(model_path):
    from khtn.governance.scoring_acceptance import strict_json
    try:
        document=strict_json(Path(model_path)/'effective_configuration.json')
        if (not isinstance(document,dict) or set(document)!={'schema_version','paths'}
                or document['schema_version']!='scoring-effective-config-v2'
                or not isinstance(document['paths'],dict)
                or set(document['paths'])!={'semantic','semantic_pure'}):
            raise ValueError('configuration inventory')
        for path,mode in [('semantic','hybrid'),('semantic_pure','pure')]:
            config=validate_effective_configuration(document['paths'][path])
            if config['mode']!=mode:
                raise ValueError('configuration mode')
        return document['paths']
    except (OSError,ValueError,KeyError,TypeError) as exc:
        raise ValueError('CONFIG_INVALID: invalid artifact effective configuration') from exc


def _merge_bidirectional(forward, reverse):
    entailment = forward["entailment"]
    contradiction = max(forward["contradiction"], reverse["contradiction"])
    neutral = max(0.0, 1.0 - entailment - contradiction)
    return {
        "entailment": entailment,
        "neutral": neutral,
        "contradiction": contradiction,
        "entailment_forward": forward["entailment"],
        "contradiction_forward": forward["contradiction"],
        "entailment_reverse": reverse["entailment"],
        "contradiction_reverse": reverse["contradiction"],
    }


def contradiction_veto(entailment, neutral, contradiction, config):
    return contradiction >= config["veto_threshold"] and \
        (contradiction - entailment) >= config["veto_margin"]


def decide_from_probabilities(entailment, neutral, contradiction, config=None):
    settings = dict(DEFAULT_CONFIG)
    if config:
        settings.update(config)
    if contradiction_veto(entailment, neutral, contradiction, settings):
        return 0.0, CONTRADICTED
    if entailment >= settings["entailment_full"] and entailment > contradiction:
        return 1.0, SUPPORTED
    if entailment >= settings["entailment_partial"] and entailment > contradiction:
        span = max(1e-6, settings["entailment_full"] - settings["entailment_partial"])
        ratio = (entailment - settings["entailment_partial"]) / span
        return min(1.0, settings["partial_min"] + (1.0 - settings["partial_min"]) * ratio), REQUIRES_REVIEW
    fraction = entailment + settings["neutral_weight"] * neutral
    if fraction < settings["partial_min"]:
        return 0.0, INSUFFICIENT
    return min(fraction, 1.0), REQUIRES_REVIEW


def meaningful_evidence(text):
    return bool(CONTENT_CHAR.search(text or ""))


def candidate_clauses(answer):
    spans = [match.group(0).strip() for match in CLAUSE.finditer(answer or "") if match.group(0).strip()]
    if spans:
        return spans
    stripped = (answer or "").strip()
    return [stripped] if stripped else []


class RubricSemanticScorer:
    def __init__(self, model_path, device="cpu", max_length=DEFAULT_MAX_LENGTH, config=None, mode="hybrid"):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        if mode not in {"hybrid", "pure"}:
            raise ValueError("mode must be hybrid or pure")
        self.model_path = str(model_path)
        self.device = torch.device(device)
        self.max_length = max_length
        self.mode = mode
        self.config = dict(DEFAULT_CONFIG)
        if config:
            self.config.update(config)
        self.ordinal = load_ordinal(self.model_path)
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_path, local_files_only=True, trust_remote_code=False)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            self.model_path, local_files_only=True, trust_remote_code=False,
            use_safetensors=True).to(self.device)
        self.model.eval()
        self.model.requires_grad_(False)
        raw_labels = {int(key): str(value).lower() for key, value in self.model.config.id2label.items()}
        self.label_index = {raw_labels[index]: index for index in raw_labels}

    @classmethod
    def load(cls, model_path=None, settings=None, device="cpu", max_length=DEFAULT_MAX_LENGTH, mode="hybrid"):
        resolved = resolve_model_path(model_path, settings)
        if resolved is None:
            return None
        try:
            return cls(resolved, device=device, max_length=max_length, config=load_config(resolved), mode=mode)
        except Exception:
            log.exception("semantic scorer failed to load from %s; scoring falls back to deterministic rules", resolved)
            return None

    @classmethod
    def load_v2(cls, model_path, *, mode):
        if mode not in ('hybrid','pure'):
            raise ValueError('CONFIG_INVALID: unsupported mode')
        configurations=load_effective_configurations(model_path)
        config=configurations['semantic' if mode=='hybrid' else 'semantic_pure']
        scorer=cls(model_path, device=config['device'], max_length=config['max_length'],
                   config=config['scoring'], mode=mode)
        # The explicit v2 ordinal policy is independent of historical receipts.
        scorer.ordinal=dict(config['ordinal'])
        scorer.effective_configuration=config
        if str(next(scorer.model.parameters()).dtype)!=config['dtype']:
            raise ValueError('CONFIG_INVALID: actual model dtype')
        return scorer

    @property
    def provenance(self):
        return PROVENANCE_MODEL

    @property
    def model_fingerprint(self):
        digest = hashlib.sha256()
        for path in sorted(Path(self.model_path).glob("*.safetensors")):
            digest.update(path.read_bytes())
        return digest.hexdigest()

    def _classify_pairs(self, pairs, batch_size=16):
        torch = self.torch
        results = []
        with torch.inference_mode():
            for start in range(0, len(pairs), batch_size):
                batch = pairs[start:start + batch_size]
                premises = [premise for premise, _ in batch]
                hypotheses = [hypothesis for _, hypothesis in batch]
                tokens = self.tokenizer(premises, hypotheses, padding=True, truncation="only_first",
                                        max_length=self.max_length, return_tensors="pt").to(self.device)
                logits = self.model(**tokens).logits.float()
                probabilities = torch.softmax(logits, dim=-1).cpu().tolist()
                for row in probabilities:
                    record = {label: 0.0 for label in LABELS}
                    for label, index in self.label_index.items():
                        if label in record:
                            record[label] = float(row[index])
                    results.append(record)
        return results

    def _classify_many(self, premise, hypotheses, batch_size=16):
        return self._classify_pairs([(premise, hypothesis) for hypothesis in hypotheses],
                                    batch_size=batch_size)

    def _classify_bidirectional(self, pairs, batch_size=16):
        forward = self._classify_pairs(pairs, batch_size=batch_size) if pairs else []
        if not self.config.get("bidirectional", 1.0):
            return forward
        reverse_pairs = [(hypothesis, premise) for premise, hypothesis in pairs]
        reverse = self._classify_pairs(reverse_pairs, batch_size=batch_size) if reverse_pairs else []
        return [_merge_bidirectional(front, back) for front, back in zip(forward, reverse)]

    def _encode(self, texts):
        torch = self.torch
        with torch.inference_mode():
            tokens = self.tokenizer(texts, padding=True, truncation=True, max_length=self.max_length,
                                    return_tensors="pt").to(self.device)
            output = self.model.base_model(**tokens).last_hidden_state
            mask = tokens["attention_mask"].unsqueeze(-1)
            pooled = (output * mask).sum(1) / mask.sum(1).clamp(min=1)
            return torch.nn.functional.normalize(pooled, dim=1)

    def select_evidence(self, answer, target, clauses=None, clause_vectors=None):
        spans = clauses if clauses is not None else candidate_clauses(answer)
        if not spans:
            return ""
        try:
            if clause_vectors is None:
                clause_vectors = self._encode(spans)
            target_vector = self._encode([target])[0]
            similarities = clause_vectors @ target_vector
            return spans[int(similarities.argmax().item())]
        except Exception:
            return spans[0]

    def _pure_award(self, criterion, probabilities, evidence, tick_scale=TICK_SCALE):
        max_points = float(criterion.get("max_points", 0) or 0)
        allowed = criterion.get("allowed_tick_values")
        fraction, status = decide_from_probabilities(
            probabilities["entailment"], probabilities["neutral"], probabilities["contradiction"], self.config)
        awarded = snap_fraction(fraction, max_points, allowed, tick_scale)
        if awarded <= 0:
            return 0.0, status, "", _reason(status, probabilities)
        if not meaningful_evidence(evidence):
            return 0.0, INSUFFICIENT, "", _reason(INSUFFICIENT, probabilities)
        return awarded, status, evidence, _reason(status, probabilities)

    def _relevant_clause(self, answer, target, siblings, clauses=None):
        spans = clauses if clauses is not None else candidate_clauses(answer)
        if len(spans) <= 1:
            return answer or ""
        distinctive = sibling_distinctive(target, siblings)
        if not distinctive:
            return answer or ""
        best, best_score = "", 0
        for span in spans:
            score = len(distinctive & expanded_terms(span))
            if score > best_score:
                best, best_score = span, score
        return best if best_score > 0 else (answer or "")

    def _scope_matches(self, target, clause):
        # A denial must concern the criterion subject. Shared object terms alone
        # (e.g. oxygen in photosynthesis vs respiration) do not establish scope.
        value=canon(target)
        predicate=re.search(r"\s(?:là|bằng|gồm|bao gồm|tạo thành|tạo|phụ thuộc|tác dụng|có|chuyển)\s",value)
        if predicate is None:
            return False
        subject=tokens(value[:predicate.start()],min_len=2)
        return bool(subject) and subject <= (expanded_terms(clause) | tokens(clause,min_len=2))

    def _hybrid_award(self, criterion, proposal, probabilities, evidence, subject_ok=True,
                      distinctive_ok=True, is_list=False, tick_scale=TICK_SCALE):
        max_points = float(criterion.get("max_points", 0) or 0)
        allowed = criterion.get("allowed_tick_values")
        contradiction = probabilities["contradiction"]
        entailment = probabilities["entailment"]
        if is_list and "entailment_forward" in probabilities:
            entailment = probabilities["entailment_forward"]
        if contradiction_veto(entailment, probabilities["neutral"], contradiction, self.config):
            return 0.0, CONTRADICTED, "", _reason(CONTRADICTED, probabilities)
        awarded_det = float(proposal["awarded_points"])
        if is_list:
            awarded_det = ordinal_cap(awarded_det, max_points, allowed,
                                      entailment, contradiction, self.ordinal)
        det_status = proposal["status"]
        evidence_ok = meaningful_evidence(evidence)
        forward_contradiction = probabilities.get("contradiction_forward", contradiction)
        can_upgrade = subject_ok and distinctive_ok and evidence_ok and \
            forward_contradiction < self.config["veto_threshold"]
        if det_status == CONTRADICTED:
            can_override = subject_ok and distinctive_ok and evidence_ok and \
                not proposal.get("rule_contradiction") and \
                contradiction < self.config["veto_threshold"]
            if can_override and entailment >= self.config["override_entailment"]:
                awarded = snap_fraction(1.0, max_points, allowed, tick_scale)
                if awarded > awarded_det:
                    return awarded, SUPPORTED, evidence, _reason(SUPPORTED, probabilities)
            return awarded_det, det_status, proposal["evidence_quote"] or "", _reason(det_status, probabilities)
        if can_upgrade:
            if entailment >= self.config["entailment_full"] and entailment > contradiction:
                base = awarded_det / max_points if max_points else 0.0
                may_upgrade = ((base == 0 and entailment >= self.config["entailment_full"])
                               or (0 < base <= 0.5 and entailment >= self.config["upgrade_strong"]))
                if may_upgrade:
                    awarded = snap_fraction(1.0, max_points, allowed, tick_scale)
                    if awarded > awarded_det:
                        return awarded, SUPPORTED, evidence, _reason(SUPPORTED, probabilities)
        if awarded_det > 0:
            return awarded_det, det_status, proposal["evidence_quote"] or "", _reason(
                det_status, probabilities)
        return 0.0, det_status, "", _reason(det_status, probabilities)

    def abstain(self, rubric, reason):
        """Represent a policy-requested non-decision without inventing a grade."""
        if not isinstance(reason,str) or not reason.strip():
            raise ValueError('ABSTENTION_REASON_REQUIRED')
        criteria=[{'criterion_id':criterion['id'],'awarded_points':0.0,
                   'max_points':float(criterion['max_points']),'reasoning':reason,
                   'evidence_quote':'','status':REQUIRES_REVIEW,'proposed_ticks':None,
                   'authoritative':False,'abstained':True,'abstention_reason':reason}
                  for criterion in rubric['criteria']]
        return _package(rubric,criteria,[],0.0,'Chưa có đề xuất điểm; cần giáo viên xem xét.')

    def infer(self, question, rubric, answer):
        raw_answer = answer or ""
        if suspicious(raw_answer):
            return _suspicious_package(rubric, raw_answer)
        hedged = hedged_frame(raw_answer)
        criteria_defs = rubric["criteria"]
        tick_scale = int(rubric.get("tick_scale") or TICK_SCALE)
        targets = [item.get("target") or item.get("description") or item.get("name") or ""
                   for item in criteria_defs]
        clauses = candidate_clauses(raw_answer) or [raw_answer]
        clause_vectors = None
        if clauses and len(clauses) <= 64:
            try:
                clause_vectors = self._encode(clauses)
            except Exception:
                clause_vectors = None
        relevant_by_index = {}
        for index, criterion in enumerate(criteria_defs):
            if (criterion.get("evaluator_kind") or "").upper() == NUMERIC_WITH_UNIT:
                continue
            siblings = [item for position, item in enumerate(targets) if position != index and item]
            relevant_by_index[index] = self._relevant_clause(raw_answer, targets[index], siblings, clauses)
        pending = [(index, criterion, targets[index]) for index, criterion in enumerate(criteria_defs)
                   if (criterion.get("evaluator_kind") or "").upper() != NUMERIC_WITH_UNIT]
        pairs = []
        keys = []
        for index, _, target in pending:
            for position, clause in enumerate(clauses):
                pairs.append((clause, target))
                keys.append((index, position))
        pair_probabilities = self._classify_bidirectional(pairs) if pairs else []
        by_index: dict[int, list[tuple[int, dict]]] = {}
        for (index, position), probability in zip(keys, pair_probabilities):
            by_index.setdefault(index, []).append((position, probability))
        support_by_index = {}
        for index, items in by_index.items():
            clean = [item for item in items if item[1]["contradiction"] < self.config["veto_threshold"]]
            pool = clean or items
            position, probability = max(pool, key=lambda item: (item[1]["entailment"], -item[1]["contradiction"]))
            support_by_index[index] = (clauses[position], probability)
        results = []
        for index, criterion in enumerate(criteria_defs):
            kind = (criterion.get("evaluator_kind") or "").upper()
            target = targets[index]
            siblings = [item for position, item in enumerate(targets) if position != index and item]
            relevant = relevant_by_index.get(index, raw_answer)
            proposal = propose_criterion(criterion, relevant if kind != NUMERIC_WITH_UNIT else raw_answer,
                                         question, siblings, tick_scale)
            if hedged and kind != NUMERIC_WITH_UNIT:
                hedged_proposal = propose_criterion(criterion, raw_answer, question, siblings, tick_scale)
                results.append({
                    "criterion_id": criterion["id"],
                    "awarded_points": float(hedged_proposal["awarded_points"]),
                    "max_points": float(criterion["max_points"]),
                    "reasoning": hedged_proposal["reasoning"],
                    "evidence_quote": hedged_proposal["evidence_quote"] or "",
                    "status": hedged_proposal["status"], "proposed_ticks": None, "authoritative": False})
                continue
            if kind == NUMERIC_WITH_UNIT:
                results.append({
                    "criterion_id": criterion["id"], "awarded_points": float(proposal["awarded_points"]),
                    "max_points": float(criterion["max_points"]), "reasoning": proposal["reasoning"],
                    "evidence_quote": proposal["evidence_quote"] or "", "status": proposal["status"],
                    "proposed_ticks": None, "authoritative": False})
                continue
            if 'components' in criterion:
                # Explicit rubric components bound the award. The model cannot
                # upgrade partial coverage to full credit for a whole sentence.
                from decimal import Decimal
                component_ticks(criterion,[],tick_scale=rubric.get('tick_scale',100))
                supported=[]
                used=[]
                # Longest phrases first makes evidence allocation independent
                # of rubric ordering; one span cannot satisfy two components.
                components=sorted(criterion['components'],key=lambda c:(-len(canon(c['target'])),c['id']))
                for component in components:
                    target_component=canon(component['target']).strip()
                    candidates=[]
                    for position,clause in enumerate(clauses):
                        if contradicts_polarity(clause,component['target']):
                            continue
                        candidates.extend((position,match.start(),match.end()) for match in
                            re.finditer(r'(?<!\w)'+re.escape(target_component)+r'(?!\w)',canon(clause)))
                    match=next((span for span in candidates if not any(
                        span[0]==old[0] and span[1]<old[2] and old[1]<span[2] for old in used)),None)
                    if match is not None:
                        supported.append(component['id'])
                        used.append(match)
                scale=rubric.get('tick_scale',100)
                details=component_ticks(criterion,supported,tick_scale=scale,return_details=True)
                ticks=details['snapped_ticks']
                awarded=float(Decimal(ticks)/scale)
                results.append({'criterion_id':criterion['id'],'awarded_points':awarded,
                    'max_points':float(criterion['max_points']),
                    'reasoning':f'Đáp ứng {len(supported)}/{len(criterion["components"])} thành phần rubric.',
                    'evidence_quote':raw_answer.strip() if ticks else '', 'component_score':details,
                    'status':SUPPORTED if awarded==criterion['max_points'] else REQUIRES_REVIEW,
                    'proposed_ticks':None,'authoritative':False})
                continue
            support_clause, probabilities = support_by_index[index]
            if proposal.get("rule_contradiction") and support_clause and support_clause != relevant:
                scoped_proposal = propose_criterion(criterion, support_clause, question, siblings, tick_scale)
                if not scoped_proposal.get("rule_contradiction"):
                    proposal = scoped_proposal
            evidence = support_clause if meaningful_evidence(support_clause) else \
                self.select_evidence(raw_answer, target, clauses, clause_vectors)
            subject_ok = subject_covered(target, raw_answer) if siblings else True
            distinctive_ok = distinctive_covered(target, raw_answer, siblings)
            is_list = target_list_components(target) is not None
            unresolved_denial=any(self._scope_matches(target, clause)
                and (contradicts_polarity(clause,target) or opposite_relation(clause,target))
                for clause in clauses)
            if unresolved_denial or opposite_relation(relevant, target) or opposite_relation(support_clause, target):
                results.append({
                    "criterion_id": criterion["id"], "awarded_points": 0.0,
                    "max_points": float(criterion["max_points"]),
                    # A zero or contradicted proposal still points to the
                    # submitted text so multi-criterion validation can retain
                    # a grounded explanation instead of falling back globally.
                    "reasoning": _reason(CONTRADICTED, probabilities),
                    "evidence_quote": (evidence or support_clause or relevant or raw_answer).strip()[:400],
                    "status": CONTRADICTED, "proposed_ticks": None, "authoritative": False})
                continue
            if self.mode == "pure":
                awarded, status, quote, reasoning = self._pure_award(
                    criterion, probabilities, evidence, tick_scale)
            else:
                awarded, status, quote, reasoning = self._hybrid_award(
                    criterion, proposal, probabilities, evidence, subject_ok, distinctive_ok, is_list,
                    tick_scale)
            results.append({
                "criterion_id": criterion["id"], "awarded_points": awarded,
                "max_points": float(criterion["max_points"]), "reasoning": reasoning,
                "evidence_quote": quote, "status": status, "proposed_ticks": None, "authoritative": False})
        total = round(sum(item["awarded_points"] for item in results), 2)
        confidence = 0.7 if self.mode == "hybrid" else 0.6
        feedback = f"Đề xuất {total:g}/{float(rubric['total_max_score']):g} cần giáo viên xác nhận."
        return _package(rubric, results, [], confidence, feedback)


def _reason(status, probabilities):
    return (f"Mô hình ngữ nghĩa {status} "
            f"(e={probabilities['entailment']:.2f}, n={probabilities['neutral']:.2f}, "
            f"c={probabilities['contradiction']:.2f}).")


def _suspicious_package(rubric, answer=""):
    grounded = (answer or "").strip()[:400]
    criteria = [{"criterion_id": criterion["id"], "awarded_points": 0.0,
                 "max_points": float(criterion["max_points"]),
                 "reasoning": "Bài làm chứa nội dung không được đánh giá.",
                 "evidence_quote": grounded, "status": REQUIRES_REVIEW, "proposed_ticks": None,
                 "authoritative": False} for criterion in rubric["criteria"]]
    return _package(rubric, criteria, ["SUSPICIOUS_CONTENT"], 0.1,
                    "Bài làm chứa nội dung không hợp lệ và cần giáo viên xem xét.")


def _package(rubric, criteria, misconceptions, confidence, feedback):
    for criterion in criteria:
        criterion.setdefault('abstained',False)
    total = round(sum(item["awarded_points"] for item in criteria), 2)
    return {
        "total_score": total,
        "max_score": float(rubric["total_max_score"]),
        "criteria_scores": criteria,
        "detected_misconceptions": list(misconceptions),
        "feedback_text": feedback,
        "confidence_score": confidence,
        "confidence_kind": "diagnostic_not_probability",
        "confidence_calibrated": False,
        "requires_review": True,
        "provenance": PROVENANCE_MODEL,
    }


def load_scoring_model(model_path=None, settings=None, device="cpu", mode="hybrid"):
    return RubricSemanticScorer.load(model_path=model_path, settings=settings, device=device, mode=mode)
