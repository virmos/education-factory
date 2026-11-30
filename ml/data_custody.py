from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, replace

DATA_CUSTODY_VERSION = "data-custody-v1"
REQUIRED_RIGHTS_PURPOSE = "model-training"
GENERATED_STATUS = "DIAGNOSTIC_ONLY"
SCOPES = ("IN_SCOPE", "OOS", "AMBIGUOUS", "INSUFFICIENT")
VERDICTS = ("AGREE", "DISAGREE", "UNRESOLVED")
SOURCE_REGISTER_RELPATH = "ml/source_register_v1.json"
SOURCE_REGISTER_SHA256 = "04dafcf5397541c6998ec71821091c96fcab2365482147d7e4e54210cecc3b64"
AUTHORIZED_RIGHTS_STATUS = "AUTHORIZED"
EXPOSURE_INVENTORY_VERSION = "data-exposure-inventory-v1"
EXPOSURE_EXPOSED = "EXPOSED"
EXPOSURE_UNTOUCHED = "UNTOUCHED"
EXPOSED_HOLDOUT_REUSED = "EXPOSED_HOLDOUT_REUSED"
HOLDOUT_SPLITS = ("confirmation", "test")


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def _sha256(value) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


@dataclass(frozen=True)
class SourceReceipt:
    source_id: str
    source_sha256: str
    rights_status: str
    allowed_purposes: tuple
    origin: str
    read_only: bool = True


@dataclass(frozen=True)
class ClassificationRecord:
    batch_id: str
    observation_id: str
    input_sha256: str
    catalog_sha256: str
    agent_id: str
    agent_run_id: str
    task_version: str
    labels: tuple
    scope: str
    evidence_spans: tuple
    created_at: str
    output_sha256: str


@dataclass(frozen=True)
class ValidationRecord:
    batch_id: str
    observation_id: str
    input_sha256: str
    catalog_sha256: str
    validator_agent_id: str
    validator_run_id: str
    blind_labels_sha256: str
    blind_commit_receipt: str
    classifier_reveal_receipt: str
    classifier_output_sha256: str
    verdict: str
    differences: tuple
    source_checks: tuple
    created_at: str
    output_sha256: str


@dataclass(frozen=True)
class HumanLabelReview:
    reviewer_id: str
    authority_registry_revision: str
    observation_sha256: str
    label_sha256: str
    independent_blind_receipt: str | None
    independent_evidence: bool
    ratings: tuple
    decision: str
    rights_purpose_reference: str
    reviewed_at: str


class DataCustody:
    def __init__(self, *, now="2026-09-11T00:00:00Z"):
        self._clock = 0
        self._now = now
        self._sources = {}
        self._observations = {}
        self._classifications = {}
        self._commits = {}
        self._reveals = {}
        self._validations = {}
        self._humans = []
        self._human_by_observation = defaultdict(list)
        self._agent_ids = set()
        self._records = []

    def _tick(self):
        self._clock += 1
        return self._clock

    def register_source(self, source):
        required = ("source_id", "source_sha256", "rights_status", "allowed_purposes", "origin")
        if any(not source.get(key) for key in required):
            raise ValueError("Source receipt requires identity, rights, purpose and origin")
        receipt = SourceReceipt(
            source_id=source["source_id"],
            source_sha256=source["source_sha256"],
            rights_status=source["rights_status"],
            allowed_purposes=tuple(source["allowed_purposes"]),
            origin=source["origin"],
        )
        self._sources[receipt.source_id] = receipt
        self._records.append(("source", receipt))
        return receipt

    def update_source(self, source_id, **changes):
        raise ValueError("Source receipts are read-only once issued")

    def seal_observation(self, observation):
        if not observation.get("observation_id") or not observation.get("text"):
            raise ValueError("Observation requires an id and text")
        generated = bool(observation.get("generated"))
        origin = observation.get("origin") or ("GENERATED" if generated else "AUTHENTIC_ADULT")
        if generated and origin != "GENERATED":
            raise ValueError("Generated rows must declare GENERATED origin")
        record = {
            "observation_id": observation["observation_id"],
            "text_sha256": _sha256(observation["text"]),
            "origin": origin,
            "generated": generated,
            "status": GENERATED_STATUS if generated else "QUARANTINED",
            "source_intake_ids": list(observation.get("source_intake_ids", [])),
            "rights_cleared": bool(observation.get("rights_cleared", False)),
            "author_id": observation.get("author_id"),
        }
        self._observations[record["observation_id"]] = record
        self._records.append(("observation", record))
        return dict(record)

    def classify(self, *, agent_id, agent_run_id, observation_id, labels, scope, evidence_spans,
                 catalog_sha256, task_version="classification-v1"):
        observation = self._observations.get(observation_id)
        if observation is None:
            raise ValueError("Observation is not sealed")
        if scope not in SCOPES:
            raise ValueError("Unknown scope")
        existing = self._classifications.get(observation_id)
        if existing is not None and existing.agent_run_id != agent_run_id:
            raise ValueError("Observation already has a classifier result for another run")
        self._agent_ids.add(agent_id)
        packed_labels = sorted((str(item[0]), str(item[1])) for item in labels)
        record = ClassificationRecord(
            batch_id=f"batch:{observation_id}",
            observation_id=observation_id,
            input_sha256=observation["text_sha256"],
            catalog_sha256=catalog_sha256,
            agent_id=agent_id,
            agent_run_id=agent_run_id,
            task_version=task_version,
            labels=tuple(packed_labels),
            scope=scope,
            evidence_spans=tuple(tuple(span) for span in evidence_spans),
            created_at=self._now,
            output_sha256=_sha256({"labels": packed_labels, "scope": scope, "spans": evidence_spans}),
        )
        self._classifications[observation_id] = record
        self._records.append(("classification", record))
        return record

    def commit_blind(self, *, validator_agent_id, validator_run_id, observation_id, labels, catalog_sha256):
        classification = self._classifications.get(observation_id)
        if classification is None:
            raise ValueError("Blind validation requires the sealed classifier batch")
        if observation_id in self._reveals:
            raise ValueError("Blind commit must precede classifier reveal")
        self._agent_ids.add(validator_agent_id)
        packed_labels = sorted((str(item[0]), str(item[1])) for item in labels)
        sequence = self._tick()
        commit = {
            "observation_id": observation_id,
            "validator_agent_id": validator_agent_id,
            "validator_run_id": validator_run_id,
            "sequence": sequence,
            "blind_labels_sha256": _sha256({"labels": packed_labels, "catalog": catalog_sha256}),
            "blind_labels": packed_labels,
            "catalog_sha256": catalog_sha256,
        }
        self._commits[observation_id] = commit
        self._records.append(("blind_commit", dict(commit)))
        return {key: commit[key] for key in ("observation_id", "validator_agent_id", "validator_run_id",
                                             "sequence", "blind_labels_sha256", "catalog_sha256")}

    def reveal_classifier(self, *, observation_id, classifier_output_sha256, agent_declared_at=None):
        commit = self._commits.get(observation_id)
        if commit is None:
            raise ValueError("Classifier reveal is inadmissible without a blind commit")
        sequence = self._tick()
        reveal = {
            "observation_id": observation_id,
            "classifier_output_sha256": classifier_output_sha256,
            "sequence": sequence,
            "agent_declared_at": agent_declared_at,
            "declared_at_trusted": False,
        }
        self._reveals[observation_id] = reveal
        self._records.append(("classifier_reveal", dict(reveal)))
        return dict(reveal)

    def validate(self, *, validator_agent_id, validator_run_id, observation_id, verdict, differences=(),
                 source_checks=()):
        classification = self._classifications.get(observation_id)
        commit = self._commits.get(observation_id)
        reveal = self._reveals.get(observation_id)
        if classification is None or commit is None or reveal is None:
            raise ValueError("Validation requires classifier output and an ordered blind commit/reveal")
        if commit["sequence"] >= reveal["sequence"]:
            raise ValueError("Blind commit must causally precede classifier reveal")
        if commit["validator_agent_id"] != validator_agent_id or commit["validator_run_id"] != validator_run_id:
            raise ValueError("Validation must be produced by the blind-committing validator")
        if verdict not in VERDICTS:
            raise ValueError("Unknown validation verdict")
        differences = tuple(tuple(item) for item in differences)
        source_checks = tuple(tuple(item) for item in source_checks)
        record = ValidationRecord(
            batch_id=classification.batch_id,
            observation_id=observation_id,
            input_sha256=classification.input_sha256,
            catalog_sha256=classification.catalog_sha256,
            validator_agent_id=validator_agent_id,
            validator_run_id=validator_run_id,
            blind_labels_sha256=commit["blind_labels_sha256"],
            blind_commit_receipt=_sha256(commit),
            classifier_reveal_receipt=_sha256(reveal),
            classifier_output_sha256=classification.output_sha256,
            verdict=verdict,
            differences=differences,
            source_checks=source_checks,
            created_at=self._now,
            output_sha256=_sha256({"verdict": verdict, "differences": list(differences)}),
        )
        self._validations[observation_id] = record
        self._records.append(("validation", record))
        return record

    def human_admission(self, *, observation_id, reviewer_ids, registry, decision, ratings,
                        rights_purpose_reference, reviewed_at=None):
        observation = self._observations.get(observation_id)
        if observation is None:
            raise ValueError("Observation is not sealed")
        ids = list(reviewer_ids)
        if len(ids) != 2 or len(set(ids)) != 2:
            raise ValueError("Exactly two distinct human reviewers are required")
        if any(reviewer_id in self._agent_ids for reviewer_id in ids):
            raise ValueError("Agents cannot populate human reviewer identities")
        if observation.get("author_id") and observation["author_id"] in ids:
            raise ValueError("An author cannot review their own row")
        revision = registry.get("revision")
        reviewers = registry.get("reviewers", {})
        for reviewer_id in ids:
            entry = reviewers.get(reviewer_id)
            if not entry or entry.get("human") is not True or entry.get("qualified") is not True:
                raise ValueError("Reviewer is not a qualified human in the operator registry")
            if entry.get("active") is not True or entry.get("independent") is not True:
                raise ValueError("Reviewer is not an active independent human")
        reviews = []
        for reviewer_id in ids:
            review = HumanLabelReview(
                reviewer_id=reviewer_id,
                authority_registry_revision=str(revision),
                observation_sha256=observation["text_sha256"],
                label_sha256=_sha256({"decision": decision, "ratings": list(ratings)}),
                independent_blind_receipt=None,
                independent_evidence=False,
                ratings=tuple(ratings),
                decision=decision,
                rights_purpose_reference=rights_purpose_reference,
                reviewed_at=reviewed_at or self._now,
            )
            reviews.append(review)
            self._humans.append(review)
            self._human_by_observation[observation_id].append(review)
            self._records.append(("human_review", review))
        observation["status"] = "HUMAN_ADJUDICATED"
        observation["human_review_ids"] = ids
        return {"observation_id": observation_id, "reviews": reviews, "count": len(reviews)}

    def relabel_origin(self, observation_id, new_origin):
        observation = self._observations.get(observation_id)
        if observation is None:
            raise ValueError("Observation is not sealed")
        if observation["origin"] == "GENERATED" and new_origin != "GENERATED":
            raise ValueError("Generated rows can never be relabeled authentic")
        observation["origin"] = new_origin
        return dict(observation)

    def observation(self, observation_id):
        record = self._observations.get(observation_id)
        if record is None:
            raise ValueError("Unknown observation")
        return dict(record)

    def blind_labels(self, observation_id):
        commit = self._commits.get(observation_id)
        if commit is None:
            raise ValueError("Blind commit missing")
        return list(commit["blind_labels"])

    def validate_agreement(self, observation_id):
        validation = self._validations.get(observation_id)
        if validation is None:
            raise ValueError("Validation record missing")
        return {"admissible": validation.verdict == "AGREE", "reason": validation.verdict}

    def human_reviews(self, observation_id):
        return tuple(self._human_by_observation.get(observation_id, []))

    def records(self):
        return tuple(self._records)


def _example_content(row):
    if isinstance(row, dict) and isinstance(row.get("content"), dict):
        return row["content"]
    return row if isinstance(row, dict) else {}


def example_content_identity(row):
    """Immutable example identity bound to content, not to id, split or path."""
    content = _example_content(row)
    top = row if isinstance(row, dict) else {}
    return _sha256({"answer": content.get("answer"),
                    "criterion_target": content.get("criterion_target", top.get("criterion_target"))})


def _exposure_index(prior_exposed):
    index = {}
    for label in sorted(prior_exposed or {}):
        rows = prior_exposed[label]
        if isinstance(rows, dict):
            rows = list(rows.values())
        for row in rows or ():
            identity = example_content_identity(row)
            index.setdefault(identity, set()).add(str(label))
    return {identity: sorted(labels) for identity, labels in index.items()}


def build_dataset_exposure_inventory(rows, *, prior_exposed=None):
    """Account for every row's origin, purpose, family, hashes and exposure.

    `prior_exposed` maps an already-exposed corpus label to its rows. A row is
    EXPOSED when its immutable content identity appears there; renaming the id,
    moving the split or renaming the family cannot clear prior exposure.
    """
    index = _exposure_index(prior_exposed)
    records = []
    for position, row in enumerate(rows or ()):
        record = row if isinstance(row, dict) else {}
        content = _example_content(record)
        identity = example_content_identity(record)
        purposes = record.get("allowed_purposes")
        records.append({
            "position": position,
            "id": record.get("id"),
            "source_id": record.get("source_id"),
            "question_family": record.get("question_family"),
            "rubric_family": record.get("rubric_family"),
            "rubric_revision": record.get("rubric_revision"),
            "content_sha256": _sha256(content),
            "origin": record.get("origin"),
            "allowed_purposes": sorted(purposes) if isinstance(purposes, (list, tuple)) else [],
            "split": record.get("split"),
            "identity_sha256": identity,
            "exposure": EXPOSURE_EXPOSED if identity in index else EXPOSURE_UNTOUCHED,
            "exposed_sources": index.get(identity, []),
        })
    return {
        "version": EXPOSURE_INVENTORY_VERSION,
        "records": records,
        "exposed_count": sum(1 for item in records if item["exposure"] == EXPOSURE_EXPOSED),
        "untouched_count": sum(1 for item in records if item["exposure"] == EXPOSURE_UNTOUCHED),
    }


def inventory_gaps(inventory):
    """Return rows whose mandatory custody metadata is absent."""
    required = ("id", "source_id", "question_family", "rubric_family", "rubric_revision",
                "content_sha256", "origin", "split")
    gaps = []
    for record in (inventory or {}).get("records", ()):
        missing = [field for field in required if not record.get(field)]
        if not record.get("allowed_purposes"):
            missing.append("allowed_purposes")
        if missing:
            gaps.append({"row_id": record.get("id"), "missing": missing})
    return gaps


def exposure_admission_errors(inventory, *, holdout_splits=HOLDOUT_SPLITS):
    """A previously exposed example cannot be admitted as a fresh holdout."""
    errors = []
    for record in (inventory or {}).get("records", ()):
        if (record.get("exposure") == EXPOSURE_EXPOSED
                and record.get("split") in holdout_splits):
            errors.append({"reason": EXPOSED_HOLDOUT_REUSED, "row_id": record.get("id"),
                           "exit_code": 2, "exposed_sources": list(record.get("exposed_sources", ()))})
    return errors


def validate_scoring_data(rows, sources, repo_root, *, purpose, require_authentic=False,
                          prior_exposed=None, withdrawn_sources=()):
    """Admit source-bound v2 rows before evaluation or training work begins.

    The source authorization registry is caller-supplied trusted input, not
    permission created by this validator. Authentic admission is separate from
    human-annotation qualification. When `prior_exposed` names already-exposed
    corpora, rows reusing their examples are refused as fresh holdouts.
    """
    from pathlib import Path
    import re
    from khtn.governance.scoring_acceptance import confined_path, strict_json, file_sha256
    errors=[]
    def reject(reason, row=None, code=2):
        errors.append({'reason':reason,'row_id':row,'exit_code':code})
    if purpose not in ('evaluation','training','regression') or type(require_authentic) is not bool:
        return [{'reason':'DATA_POLICY_INVALID','exit_code':3}]
    if not isinstance(rows,list) or not rows or not isinstance(sources,dict) or not sources:
        return [{'reason':'DATA_INVENTORY_INVALID','exit_code':2}]
    withdrawn=set(withdrawn_sources or ())
    seen=set();loaded={}
    for row in rows:
        try:
            identity=row.get('id')
            required=('id','source_id','source_record_id','question_family','rubric_family',
                      'source_template_family','label_provenance')
            if any(not isinstance(row.get(key),str) or not row[key].strip() for key in required):
                raise ValueError('DATA_IDENTITY_INVALID')
            if identity in seen:raise ValueError('DATA_IDENTITY_INVALID')
            seen.add(identity)
            if (not isinstance(row['rubric_revision'],str)
                    or re.fullmatch(r'[0-9a-f]{64}',row['rubric_revision']) is None
                    or row['split'] not in ('development','calibration','confirmation','regression')):
                raise ValueError('DATA_IDENTITY_INVALID')
            source=sources[row['source_id']]
            if source['source_id']!=row['source_id']:raise ValueError('SOURCE_IDENTITY_MISMATCH')
            if row['source_id'] in withdrawn:raise ValueError('SOURCE_WITHDRAWN')
            for record in (row,source):
                if (record['origin'] not in ('SYNTHETIC','AUTHENTIC')
                        or type(record['authentic']) is not bool
                        or record['authentic'] != (record['origin']=='AUTHENTIC')):
                    raise ValueError('ORIGIN_INVALID')
                purposes=record['allowed_purposes']
                if (not isinstance(purposes,list) or any(not isinstance(p,str) for p in purposes)
                        or len(set(purposes))!=len(purposes) or purpose not in purposes):
                    raise ValueError('PURPOSE_UNAUTHORIZED')
            if row['origin']!=source['origin']:raise ValueError('ORIGIN_INVALID')
            if source['rights_status']!='AUTHORIZED':raise ValueError('SOURCE_UNAUTHORIZED')
            source_path=confined_path(Path(repo_root),source['path'])
            if row['source_id'] not in loaded:
                digest=file_sha256(source_path)
                if digest!=source['sha256']:raise ValueError('SOURCE_HASH_MISMATCH')
                loaded[row['source_id']]=(digest,strict_json(source_path))
            digest,content=loaded[row['source_id']]
            if row['source_sha256']!=digest:raise ValueError('SOURCE_HASH_MISMATCH')
            if digest=='9528fd00a071ace6c2eac3c5662e96e512d1c6ffbdb78ae608ebaa22e81a3b65' and (
                    purpose!='regression' or row['split']!='regression'):
                raise ValueError('CONSUMED_REGRESSION_CORPUS')
            original=content[row['source_record_id']]
            if _canonical(row['content'])!=_canonical(original):raise ValueError('SOURCE_CONTENT_MISMATCH')
            if require_authentic and not row['authentic']:
                reject('AUTHENTIC_EVIDENCE_REQUIRED',identity,4)
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            reason=str(exc) if isinstance(exc,ValueError) and str(exc).isupper() else 'DATA_PROVENANCE_INVALID'
            reject(reason,row.get('id') if isinstance(row,dict) else None)
    if prior_exposed is not None:
        inventory=build_dataset_exposure_inventory(rows,prior_exposed=prior_exposed)
        errors.extend(exposure_admission_errors(inventory))
    return errors


def execute_admitted_scoring_data(rows_path, sources_path, repo_root, *, purpose, operation,
                                  require_authentic=False):
    """Read validated content once, fence its inputs, and withhold drifted results.

    Operations receive in-memory content snapshots rather than rereading mutable
    source paths. This wrapper does not grant rights or publish model artifacts.
    """
    import copy
    from pathlib import Path
    from khtn.governance.scoring_acceptance import strict_json, confined_path, file_sha256
    paths=[Path(rows_path).resolve(),Path(sources_path).resolve()]
    before={str(path):file_sha256(path) for path in paths}
    rows=strict_json(paths[0]);sources=strict_json(paths[1])
    if not isinstance(sources,dict):raise ValueError('DATA_ADMISSION_REJECTED')
    try:
        for source in sources.values():
            path=confined_path(Path(repo_root),source['path'])
            before[str(path)]=file_sha256(path)
        errors=validate_scoring_data(rows,sources,repo_root,purpose=purpose,require_authentic=require_authentic)
    except (OSError,ValueError,TypeError,KeyError):
        raise ValueError('DATA_ADMISSION_REJECTED') from None
    if errors:raise ValueError('DATA_ADMISSION_REJECTED: '+','.join(sorted({e['reason'] for e in errors})))
    def unchanged():
        try:return all(file_sha256(Path(name))==digest for name,digest in before.items())
        except OSError:return False
    if not unchanged():raise ValueError('DATA_INPUT_DRIFT')
    result=operation(copy.deepcopy([row['content'] for row in rows]))
    if not unchanged():raise ValueError('DATA_INPUT_DRIFT')
    return {'result':result,'purpose':purpose,'input_sha256':before,'serving_authorized':False}


TRAINING_MANIFEST_SCHEMA="scoring-training-data-v1"
TRAINING_SPLITS=("train","dev","test")
TRAINING_PURPOSES=("training","evaluation","regression")


def _repository_root():
    from pathlib import Path
    return Path(__file__).resolve().parents[1]


def _pinned_source_register_sha256():
    from khtn.governance.scoring_acceptance import file_sha256
    return file_sha256(_repository_root()/SOURCE_REGISTER_RELPATH)


_DEFAULT_IGNORABLE_RANGES=(
    (0x00AD,0x00AD),(0x034F,0x034F),(0x061C,0x061C),(0x115F,0x1160),(0x17B4,0x17B5),
    (0x180B,0x180F),(0x200B,0x200F),(0x202A,0x202E),(0x2060,0x206F),(0x3164,0x3164),
    (0xFE00,0xFE0F),(0xFEFF,0xFEFF),(0xFFA0,0xFFA0),(0xFFF0,0xFFF8),(0x1BCA0,0x1BCA3),
    (0x1D173,0x1D17A),(0xE0000,0xE0FFF))


def _is_default_ignorable(character):
    code=ord(character)
    return any(low<=code<=high for low,high in _DEFAULT_IGNORABLE_RANGES)


_INVISIBLE_SYMBOLS={"\u2800","\ufffc","\u3164"}


_CONTROL_WHITESPACE_TRANSLATION={ord(character):" " for character in "\t\n\r\v\f\u0085"}


def _normalized_identity(value):
    import re
    import unicodedata
    if not isinstance(value,str):
        return value
    text=unicodedata.normalize("NFKC",value).casefold().translate(_CONTROL_WHITESPACE_TRANSLATION)
    kept=[character for character in text
          if unicodedata.category(character) not in ("Cc","Cf","Mn","Mc","Me","Cn","Co")
          and not _is_default_ignorable(character)
          and character not in _INVISIBLE_SYMBOLS]
    return re.sub(r"\s+"," ","".join(kept)).strip()


def _source_register_bound(declared):
    import re
    if not isinstance(declared,str) or re.fullmatch(r"[0-9a-f]{64}",declared) is None:
        return False
    try:
        actual=_pinned_source_register_sha256()
    except (OSError,ValueError,TypeError):
        return False
    return actual==SOURCE_REGISTER_SHA256 and declared==actual


def _manifest_authority_errors(manifest,*,purpose,require_authentic=False):
    errors=[]
    def reject(reason,code=2):errors.append({'reason':reason,'exit_code':code})
    allowed=manifest.get('allowed_purposes')
    if (not isinstance(allowed,list) or not allowed
            or any(not isinstance(item,str) or not item for item in allowed)
            or len(set(allowed))!=len(allowed) or purpose not in allowed):
        reject('PURPOSE_UNAUTHORIZED')
    origin=manifest.get('origin')
    if not _synthetic_or_authentic(origin) or type(manifest.get('authentic')) is not bool:
        reject('ORIGIN_INVALID')
    elif manifest['authentic']!=_authentic_origin(origin):
        reject('ORIGIN_INVALID')
    elif not _authentic_origin(origin) and manifest.get('diagnostic_only') is not True:
        reject('PURPOSE_UNAUTHORIZED')
    if manifest.get('rights_status')!=AUTHORIZED_RIGHTS_STATUS:
        reject('SOURCE_UNAUTHORIZED')
    if not _source_register_bound(manifest.get('source_register_sha256')):
        reject('SOURCE_REGISTER_UNBOUND')
    if manifest.get('production_dispatch')!='DEFAULT_OFF':
        reject('PURPOSE_UNAUTHORIZED')
    if require_authentic and not manifest.get('authentic'):
        reject('AUTHENTIC_EVIDENCE_REQUIRED',4)
    return errors


def _authentic_origin(origin):
    return isinstance(origin,str) and origin.startswith("AUTHENTIC")


def _synthetic_or_authentic(origin):
    if not isinstance(origin,str) or not origin:
        return False
    return origin.startswith("SYNTHETIC") or origin.startswith("AUTHENTIC")


def load_scoring_training_splits(data_root):
    """Read the manifest and train/dev/test bytes once, before any model load."""
    from pathlib import Path
    root=Path(data_root)
    manifest_path=root/"manifest.json"
    manifest_raw=manifest_path.read_bytes()
    manifest=json.loads(manifest_raw.decode("utf-8"))
    splits={}
    for name in TRAINING_SPLITS:
        path=root/(name+".jsonl")
        if not path.is_file():
            raise ValueError("TRAINING_FILE_MISSING")
        raw=path.read_text(encoding="utf-8")
        splits[name]=[json.loads(line) for line in raw.splitlines() if line.strip()]
    return manifest,splits


def validate_scoring_training_data(manifest,splits,data_root,*,purpose,require_authentic=False,
                                   withdrawn_sources=()):
    """Admit a file-backed scoring training corpus before imports or fitting.

    The manifest is the caller-supplied trusted source registry; this validator
    never grants rights and never upgrades a machine-labeled corpus to authentic.
    """
    from pathlib import Path
    from khtn.governance.scoring_acceptance import file_sha256
    if purpose not in TRAINING_PURPOSES or type(require_authentic) is not bool:
        return [{'reason':'DATA_POLICY_INVALID','exit_code':3}]
    if not isinstance(manifest,dict) or manifest.get('schema_version')!=TRAINING_MANIFEST_SCHEMA:
        return [{'reason':'TRAINING_MANIFEST_INVALID','exit_code':2}]
    errors=_manifest_authority_errors(manifest,purpose=purpose,require_authentic=require_authentic)
    withdrawn=set(withdrawn_sources or ())
    def reject(reason,code=2):errors.append({'reason':reason,'exit_code':code})
    origin=manifest.get('origin')
    files=manifest.get('files')
    if not isinstance(files,dict) or set(files)!=set(TRAINING_SPLITS):
        return [{'reason':'TRAINING_INVENTORY_INVALID','exit_code':2}]
    seen=set()
    for name in TRAINING_SPLITS:
        entry=files.get(name)
        try:
            if not isinstance(entry,dict):raise ValueError('TRAINING_INVENTORY_INVALID')
            path=Path(data_root)/(name+'.jsonl')
            if not path.is_file():raise ValueError('TRAINING_FILE_MISSING')
            digest=file_sha256(path)
            if digest!=entry.get('sha256'):raise ValueError('TRAINING_FILE_HASH_MISMATCH')
            rows=splits.get(name)
            if not isinstance(rows,list) or len(rows)!=entry.get('rows'):
                raise ValueError('TRAINING_INVENTORY_INVALID')
            for row in rows:
                if row.get('split')!=name:raise ValueError('TRAINING_SPLIT_MISMATCH')
                if row.get('source_id') in withdrawn:raise ValueError('SOURCE_WITHDRAWN')
                if row.get('origin')!=origin:raise ValueError('ORIGIN_INVALID')
                if type(row.get('authentic')) is not bool or row['authentic']!=manifest['authentic']:
                    raise ValueError('ORIGIN_INVALID')
                identity=row.get('id')
                if not isinstance(identity,str) or not identity.strip() or identity in seen:
                    raise ValueError('DATA_IDENTITY_INVALID')
                seen.add(identity)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            reason=str(exc) if isinstance(exc,ValueError) and str(exc).isupper() else 'TRAINING_DATA_INVALID'
            reject(reason)
    pair_splits={}
    normalized_pair_splits={}
    for name in TRAINING_SPLITS:
        rows=splits.get(name)
        if not isinstance(rows,list):
            continue
        for row in rows:
            if not isinstance(row,dict):
                continue
            pair=(row.get('answer'),row.get('criterion_target'))
            pair_splits.setdefault(pair,set()).add(name)
            normalized_pair=(_normalized_identity(row.get('answer')),
                             _normalized_identity(row.get('criterion_target')))
            normalized_pair_splits.setdefault(normalized_pair,set()).add(name)
    for names in pair_splits.values():
        if len(names)>1:
            reject('DATA_SPLIT_LEAKAGE')
    for names in normalized_pair_splits.values():
        if len(names)>1:
            reject('DATA_SPLIT_LEAKAGE')
    return errors


def admit_scoring_training_data(data_root,*,purpose,operation=None,require_authentic=False,
                                withdrawn_sources=()):
    """Validate the scoring training corpus, fence its bytes and run on snapshots.

    No tokenizer/model load or optimizer step may occur before this call returns;
    `operation` receives deep-copied in-memory splits and drift withholds output.
    """
    import copy
    from pathlib import Path
    from khtn.governance.scoring_acceptance import file_sha256
    root=Path(data_root).resolve()
    paths=[root/'manifest.json',*(root/(name+'.jsonl') for name in TRAINING_SPLITS),
           _repository_root()/SOURCE_REGISTER_RELPATH]
    before={str(path):file_sha256(path) for path in paths}
    try:
        manifest,splits=load_scoring_training_splits(root)
    except (OSError,ValueError,TypeError,KeyError):
        raise ValueError('DATA_ADMISSION_REJECTED') from None
    errors=validate_scoring_training_data(manifest,splits,root,purpose=purpose,
                                          require_authentic=require_authentic,
                                          withdrawn_sources=withdrawn_sources)
    if errors:raise ValueError('DATA_ADMISSION_REJECTED: '+','.join(sorted({e['reason'] for e in errors})))
    def unchanged():
        try:return all(file_sha256(Path(name))==digest for name,digest in before.items())
        except OSError:return False
    if not unchanged():raise ValueError('DATA_INPUT_DRIFT')
    result=None
    if operation is not None:
        result=operation(copy.deepcopy(splits))
        if not unchanged():raise ValueError('DATA_INPUT_DRIFT')
    return {'splits':splits,'manifest':manifest,'input_sha256':before,'result':result,
            'purpose':purpose,'serving_authorized':False}


def _manifest_file_entry(manifest,name):
    from pathlib import Path
    for key in ('files','auxiliary_files'):
        group=manifest.get(key)
        if isinstance(group,dict):
            for entry in group.values():
                if isinstance(entry,dict) and Path(str(entry.get('path',''))).name==name:
                    return entry
    return None


def _eval_file_integrity_errors(data_path,entry):
    from pathlib import Path
    from khtn.governance.scoring_acceptance import file_sha256
    errors=[]
    try:
        if file_sha256(data_path)!=entry.get('sha256'):
            errors.append({'reason':'TRAINING_FILE_HASH_MISMATCH','exit_code':2})
        rows=[json.loads(line) for line in Path(data_path).read_text(encoding='utf-8').splitlines() if line.strip()]
        if not rows or any(not isinstance(row,dict) for row in rows):
            errors.append({'reason':'TRAINING_DATA_INVALID','exit_code':2})
        elif entry.get('rows') is not None and len(rows)!=entry.get('rows'):
            errors.append({'reason':'TRAINING_INVENTORY_INVALID','exit_code':2})
    except (OSError,ValueError,TypeError):
        errors.append({'reason':'TRAINING_DATA_INVALID','exit_code':2})
    return errors


def validate_scoring_eval_manifest(manifest,data_root,data_path,*,purpose,require_authentic=False):
    from pathlib import Path
    if not isinstance(manifest,dict):
        return [{'reason':'TRAINING_MANIFEST_INVALID','exit_code':2}]
    name=Path(data_path).name
    if manifest.get('schema_version')==TRAINING_MANIFEST_SCHEMA:
        try:
            _,splits=load_scoring_training_splits(data_root)
        except (OSError,ValueError,TypeError,KeyError):
            return [{'reason':'TRAINING_INVENTORY_INVALID','exit_code':2}]
        errors=validate_scoring_training_data(manifest,splits,data_root,purpose=purpose,
                                              require_authentic=require_authentic)
        if name not in TRAINING_SPLITS:
            entry=_manifest_file_entry(manifest,name)
            errors.extend([{'reason':'TRAINING_INVENTORY_INVALID','exit_code':2}] if entry is None
                          else _eval_file_integrity_errors(data_path,entry))
        return errors
    errors=_manifest_authority_errors(manifest,purpose=purpose,require_authentic=require_authentic)
    entry=_manifest_file_entry(manifest,name)
    errors.extend([{'reason':'TRAINING_INVENTORY_INVALID','exit_code':2}] if entry is None
                  else _eval_file_integrity_errors(data_path,entry))
    return errors


def admit_scoring_eval_data(data_path,*,purpose,operation=None,require_authentic=False):
    import copy
    from pathlib import Path
    from khtn.governance.scoring_acceptance import file_sha256
    path=Path(data_path).resolve()
    root=path.parent
    manifest_path=root/'manifest.json'
    register_path=_repository_root()/SOURCE_REGISTER_RELPATH
    try:
        before={str(manifest_path):file_sha256(manifest_path),str(path):file_sha256(path),
                str(register_path):file_sha256(register_path)}
        manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    except (OSError,ValueError,TypeError):
        raise ValueError('DATA_ADMISSION_REJECTED') from None
    errors=validate_scoring_eval_manifest(manifest,root,path,purpose=purpose,
                                          require_authentic=require_authentic)
    if errors:raise ValueError('DATA_ADMISSION_REJECTED: '+','.join(sorted({e['reason'] for e in errors})))
    def unchanged():
        try:return all(file_sha256(Path(name))==digest for name,digest in before.items())
        except OSError:return False
    if not unchanged():raise ValueError('DATA_INPUT_DRIFT')
    rows=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    result=None
    if operation is not None:
        result=operation(copy.deepcopy(rows))
        if not unchanged():raise ValueError('DATA_INPUT_DRIFT')
    return {'rows':rows,'manifest':manifest,'input_sha256':before,'result':result,
            'purpose':purpose,'serving_authorized':False}


def verify_scoring_training_inputs(input_sha256):
    from pathlib import Path
    from khtn.governance.scoring_acceptance import file_sha256
    for name,digest in input_sha256.items():
        if file_sha256(Path(name))!=digest:raise ValueError('DATA_INPUT_DRIFT')
    return True


WITHDRAWAL_VERSION = "data-withdrawal-v1"
MANIFEST_STATES = ("SEALED", "MINIMIZED", "WITHDRAWN", "INVALIDATED")
DERIVED_MANIFEST_KINDS = ("calibration", "checkpoint", "evaluation", "qualification")
SOURCE_WITHDRAWN = "SOURCE_WITHDRAWN"
LABEL_SUCCESSOR_CREATED = "LABEL_SUCCESSOR_CREATED"
LABEL_OBSERVATION_UNKNOWN = "LABEL_OBSERVATION_UNKNOWN"
LABEL_REVISION_CONFLICT = "LABEL_REVISION_CONFLICT"
SEALED_GOLD_IMMUTABLE = "SEALED_GOLD_IMMUTABLE"
SEALED_MANIFEST_NOT_ACTIVE = "SEALED_MANIFEST_NOT_ACTIVE"


@dataclass(frozen=True)
class SealedManifest:
    manifest_id: str
    kind: str
    rows: tuple
    source_ids: tuple
    dependencies: tuple
    gold: tuple
    sealed_sha256: str
    state: str
    predecessor_id: str | None = None
    successor_id: str | None = None
    withdrawal_reason: str | None = None
    created_at: str = "2026-09-11T00:00:00Z"

    def as_dict(self):
        return {
            "manifest_id": self.manifest_id,
            "kind": self.kind,
            "source_ids": list(self.source_ids),
            "dependencies": list(self.dependencies),
            "sealed_sha256": self.sealed_sha256,
            "state": self.state,
            "predecessor_id": self.predecessor_id,
            "successor_id": self.successor_id,
            "withdrawal_reason": self.withdrawal_reason,
            "created_at": self.created_at,
            "row_count": len(self.rows),
            "gold_count": len(self.gold),
        }


def _manifest_binding(manifest_id, kind, rows, source_ids, dependencies, gold, predecessor_id):
    return _sha256({"manifest_id": manifest_id, "kind": kind, "rows": list(rows),
                    "source_ids": list(source_ids), "dependencies": list(dependencies),
                    "gold": list(gold), "predecessor_id": predecessor_id})


def seal_manifest(*, manifest_id, kind, rows, source_ids, dependencies=(), gold=(),
                  predecessor_id=None, created_at="2026-09-11T00:00:00Z"):
    rows = tuple(rows)
    gold = tuple(gold)
    source_ids = tuple(source_ids)
    dependencies = tuple(dependencies)
    binding = _manifest_binding(manifest_id, kind, rows, source_ids, dependencies, gold, predecessor_id)
    return SealedManifest(manifest_id=manifest_id, kind=kind, rows=rows, source_ids=source_ids,
                          dependencies=dependencies, gold=gold, sealed_sha256=binding,
                          state="SEALED", predecessor_id=predecessor_id, created_at=created_at)


def manifest_gold(manifest):
    return tuple(manifest.gold)


def assert_sealed_binding(manifest, *, expected_sha256):
    if manifest.sealed_sha256 != expected_sha256:
        raise ValueError(SEALED_GOLD_IMMUTABLE)
    return True


def minimize_manifest(manifest, *, state=None):
    resolved = state or ("WITHDRAWN" if manifest.state == "WITHDRAWN" else "MINIMIZED")
    return SealedManifest(
        manifest_id=manifest.manifest_id, kind=manifest.kind, rows=(), source_ids=manifest.source_ids,
        dependencies=manifest.dependencies, gold=(), sealed_sha256=manifest.sealed_sha256,
        state=resolved, predecessor_id=manifest.predecessor_id, successor_id=manifest.successor_id,
        withdrawal_reason=manifest.withdrawal_reason, created_at=manifest.created_at)


def manifest_review_eligibility(manifest, *, withdrawn_sources):
    blocked = sorted(set(manifest.source_ids) & set(withdrawn_sources))
    return {"eligible": not blocked, "blocked_sources": blocked,
            "reason": SOURCE_WITHDRAWN if blocked else None}


def invalidate_dependents(manifests, *, root_ids, reason, include_roots=True):
    invalid = set(root_ids) if include_roots else set()
    changed = True
    while changed:
        changed = False
        for manifest in manifests:
            if manifest.manifest_id in invalid:
                continue
            if invalid & set(manifest.dependencies):
                invalid.add(manifest.manifest_id)
                changed = True
    invalidated = []
    retained = []
    for manifest in manifests:
        if manifest.manifest_id in invalid:
            flagged = replace(manifest, state="INVALIDATED", withdrawal_reason=reason)
            invalidated.append(minimize_manifest(flagged, state="INVALIDATED"))
        else:
            retained.append(manifest)
    return {
        "version": WITHDRAWAL_VERSION,
        "reason": reason,
        "root_manifest_ids": sorted(set(root_ids)),
        "invalidated_ids": sorted(invalid),
        "invalidated": invalidated,
        "retained": retained,
    }


def withdraw_source(manifests, source_id, *, reason, withdrawn_at="2026-09-11T00:00:00Z"):
    roots = [manifest.manifest_id for manifest in manifests if source_id in manifest.source_ids]
    report = invalidate_dependents(manifests, root_ids=roots, reason=reason, include_roots=True)
    affected = next((manifest for manifest in manifests if source_id in manifest.source_ids), None)
    eligibility = (manifest_review_eligibility(affected, withdrawn_sources={source_id})
                   if affected is not None
                   else {"eligible": True, "blocked_sources": [], "reason": None})
    report.update({
        "withdrawn_source": source_id,
        "withdrawn_at": withdrawn_at,
        "root_manifest_ids": roots,
        "review_eligibility": eligibility,
    })
    return report


def _label_sha(row):
    return _sha256(row.get("label"))


def correct_label(manifest, *, observation_id, corrected_label, created_at="2026-09-11T00:00:00Z"):
    if manifest.state != "SEALED":
        raise ValueError(SEALED_MANIFEST_NOT_ACTIVE)
    targets = [row for row in manifest.rows if row.get("observation_id") == observation_id]
    if not targets:
        raise ValueError(LABEL_OBSERVATION_UNKNOWN)
    original = targets[0]
    if _label_sha(original) == _sha256(corrected_label):
        raise ValueError(LABEL_REVISION_CONFLICT)
    revised_rows = tuple(
        ({**row, "label": corrected_label, "supersedes_label_sha256": _label_sha(row),
          "label_revision": int(row.get("label_revision", 1)) + 1}
         if row.get("observation_id") == observation_id else row)
        for row in manifest.rows)
    revised_gold = tuple(
        ({"observation_id": row.get("observation_id"), "label": corrected_label,
          "label_revision": int(row.get("label_revision", 1)) + 1,
          "supersedes_label_sha256": _label_sha(row)}
         if row.get("observation_id") == observation_id else row)
        for row in manifest.gold)
    successor_id = f"{manifest.manifest_id}:succ-{_sha256(corrected_label)[:12]}"
    successor = seal_manifest(manifest_id=successor_id, kind=manifest.kind, rows=revised_rows,
                              source_ids=manifest.source_ids,
                              dependencies=manifest.dependencies + (manifest.manifest_id,),
                              gold=revised_gold, predecessor_id=manifest.manifest_id,
                              created_at=created_at)
    return {
        "version": WITHDRAWAL_VERSION,
        "status": LABEL_SUCCESSOR_CREATED,
        "observation_id": observation_id,
        "predecessor": manifest,
        "successor": successor,
        "predecessor_id": manifest.manifest_id,
        "successor_id": successor_id,
        "original_label": original.get("label"),
        "corrected_label": corrected_label,
    }


def assert_sealed_gold_preserved(predecessor, successor, *, observation_id):
    original = [row for row in predecessor.rows if row.get("observation_id") == observation_id]
    retained = [row for row in successor.rows if row.get("observation_id") == observation_id]
    if not original or not retained:
        raise ValueError(LABEL_OBSERVATION_UNKNOWN)
    if retained[0].get("supersedes_label_sha256") != _label_sha(original[0]):
        raise ValueError(SEALED_GOLD_IMMUTABLE)
    return True
