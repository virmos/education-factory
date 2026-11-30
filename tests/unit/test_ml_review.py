import pytest
import torch
import json
from types import SimpleNamespace
from ml.objectives import observation_contrastive_loss, observation_listwise_loss, observation_ranking_loss
from ml.selection import fit_margin_policy, fit_policy, compare_selective
from ml.data_contract import Observation, validate_dataset


def test_rank_loss_prefers_correct_order_and_handles_multilabel_and_oos():
    labels = torch.tensor([[1., 1., 0.], [0., 0., 0.]])
    good = torch.tensor([[3., 2., -2.], [-3., -3., -3.]], requires_grad=True)
    wrong = torch.tensor([[-2., 2., 3.], [3., 3., 3.]], requires_grad=True)
    assert observation_ranking_loss(good, labels) < observation_ranking_loss(wrong, labels)
    loss = observation_ranking_loss(wrong, labels)
    loss.backward()
    assert wrong.grad[0, 0] < 0 and wrong.grad[0, 2] > 0
    assert (wrong.grad[1] > 0).all()
    assert torch.isfinite(observation_ranking_loss(good[:1], torch.ones(1, 3)))
    with pytest.raises(ValueError):
        observation_ranking_loss(good, torch.ones(2, 2))


def test_listwise_loss_prefers_relevant_concepts_and_keeps_no_match_anchor():
    labels = torch.tensor([[1., 1., 0.], [0., 0., 0.]])
    good = torch.tensor([[3., 2., -2.], [-3., -3., -3.]], requires_grad=True)
    wrong = torch.tensor([[-2., 2., 3.], [3., 3., 3.]], requires_grad=True)
    assert observation_listwise_loss(good, labels) < observation_listwise_loss(wrong, labels)
    loss = observation_listwise_loss(wrong, labels)
    loss.backward()
    assert wrong.grad[0, 0] < 0 and wrong.grad[0, 2] > 0
    assert (wrong.grad[1] > 0).all()
    with pytest.raises(ValueError):
        observation_listwise_loss(good, torch.ones(2, 2))


def test_contrastive_loss_prefers_positive_catalog_item_and_penalizes_no_match_peak():
    labels = torch.tensor([[1., 0., 0.], [0., 0., 0.]])
    good = torch.tensor([[.9, .1, .0], [.0, .1, .2]], requires_grad=True)
    wrong = torch.tensor([[.1, .9, .0], [.0, .8, .2]], requires_grad=True)
    good_loss = observation_contrastive_loss(good, labels)
    wrong_loss = observation_contrastive_loss(wrong, labels)
    assert good_loss < wrong_loss
    good_loss.backward()
    assert torch.isfinite(good.grad).all()
    with pytest.raises(ValueError):
        observation_contrastive_loss(good, torch.ones(2, 2))


def test_contrastive_hard_negative_margin_is_optional_and_directional():
    labels = torch.tensor([[1., 0., 0.], [0., 0., 0.]])
    close = torch.tensor([[.4, .7, .1], [.0, .1, .2]], requires_grad=True)
    separated = torch.tensor([[.8, .3, .1], [.0, .1, .2]], requires_grad=True)
    close_loss = observation_contrastive_loss(
        close,
        labels,
        hard_negative_margin=.1,
        hard_negative_weight=1.0,
    )
    separated_loss = observation_contrastive_loss(
        separated,
        labels,
        hard_negative_margin=.1,
        hard_negative_weight=1.0,
    )
    assert separated_loss < close_loss
    close_loss.backward()
    assert close.grad[0, 1] > 0 and close.grad[0, 0] < 0
    with pytest.raises(ValueError):
        observation_contrastive_loss(close.detach(), labels, hard_negative_margin=-.1)
    with pytest.raises(ValueError):
        observation_contrastive_loss(close.detach(), labels, hard_negative_weight=-.1)


def test_temperature_scaler_is_deterministic_and_conditional():
    from ml.selection import apply_temperature_scaling, fit_temperature_scaler, temperature_nll

    rows = [
        {'id': 'a', 'split': 'dev', 'labels': {'x': 1, 'y': 0, 'z': 0}},
        {'id': 'b', 'split': 'dev', 'labels': {'x': 0, 'y': 1, 'z': 0}},
        {'id': 'oos', 'split': 'dev', 'labels': {'x': 0, 'y': 0, 'z': 0}},
    ]
    predictions = {
        'a': {'x': .40, 'y': .35, 'z': .25},
        'b': {'x': .35, 'y': .40, 'z': .25},
        'oos': {'x': .30, 'y': .29, 'z': .28},
    }
    first = fit_temperature_scaler(rows, predictions, min_temperature=.05, max_temperature=5, grid_size=33)
    second = fit_temperature_scaler(rows, predictions, min_temperature=.05, max_temperature=5, grid_size=33)
    assert first == second
    assert first['calibrated_nll'] <= first['baseline_nll']
    assert first['conditional_probability_calibrated']
    assert not first['probability_calibrated']
    probabilities = apply_temperature_scaling(predictions['a'], first['temperature'])
    assert sum(probabilities.values()) == pytest.approx(1.0)
    assert temperature_nll(rows, predictions, first['temperature']) == pytest.approx(first['calibrated_nll'])
    with pytest.raises(ValueError):
        fit_temperature_scaler([dict(rows[0], split='test')], {'a': predictions['a']})


def test_policy_is_dev_only_and_cannot_hide_bad_coverage():
    rows = [{'id': 'a', 'text': 'x', 'split': 'dev', 'labels': {'x': 1, 'y': 0}},
            {'id': 'b', 'text': 'x', 'split': 'dev', 'labels': {'x': 0, 'y': 0}}]
    preds = {'a': {'x': .9, 'y': .1}, 'b': {'x': .95, 'y': .1}}
    assert fit_policy(rows, preds)['status'] == 'NO_FEASIBLE_POLICY'
    rows[0]['split'] = 'test'
    with pytest.raises(ValueError):
        fit_policy(rows, preds)


def test_margin_policy_can_reject_ambiguous_no_match_rows():
    rows = [
        {'id': 'a', 'text': 'x', 'split': 'dev', 'labels': {'x': 1, 'y': 0, 'z': 0}},
        {'id': 'b', 'text': 'x', 'split': 'dev', 'labels': {'x': 0, 'y': 1, 'z': 0}},
        {'id': 'o', 'text': 'x', 'split': 'dev', 'labels': {'x': 0, 'y': 0, 'z': 0}},
    ]
    preds = {
        'a': {'x': .9, 'y': .1, 'z': .0},
        'b': {'x': .2, 'y': .8, 'z': .0},
        'o': {'x': .7, 'y': .69, 'z': .1},
    }
    selected = fit_margin_policy(rows, preds)
    assert selected['status'] == 'SELECTED'
    assert selected['policy']['coverage'] == 1.0
    assert selected['policy']['oos'] == 0.0


def test_selective_comparison_rejects_unmatched_coverage():
    a = {'a': {'eligible': True, 'emitted': 1, 'top1': 1},
         'b': {'eligible': True, 'emitted': 1, 'top1': 0}}
    b = {'a': {'eligible': True, 'emitted': 1, 'top1': 1},
         'b': {'eligible': True, 'emitted': 0, 'top1': 0}}
    assert not compare_selective(a, b)['comparable']
    same = compare_selective(a, a)
    assert same['estimate'] == 0 and same['ci95'] == [0, 0]


def test_generator_cannot_masquerade_as_independent_split_authors():
    # Use a minimal public synthetic fixture; no dependency on local corpus.
    row = dict(id='a', text='Quan sát phản ứng tạo khí', content_version='v', rights_id='r',
               author_id='codex-synthetic-generator-v1-train', source_family='s1', scenario_family='f1',
               paraphrase_origin='p1', labels={'x': 1}, ambiguous=False, no_match=False,
               generated=True, split='train', authored_at='2026-01-01T00:00:00+00:00')
    other = {**row, 'id': 'b', 'text': 'Giải thích sự biến đổi chất trong thí nghiệm',
             'author_id': 'codex-synthetic-generator-v1-test', 'source_family': 's2',
             'scenario_family': 'f2', 'paraphrase_origin': 'p2', 'split': 'test'}
    report, _ = validate_dataset([row, other], {'x'}, 'v', {}, {}, experimental=True)
    assert 'GENERATOR_SPLIT_LEAKAGE' in {e['code'] for e in report['errors']}


def test_bm25_normalization_and_fusion_ties():
    from ml.retrieval import BM25, reciprocal_rank_fusion, weighted_reciprocal_rank_fusion
    index = BM25({'a': 'Đổi đơn vị thể tích', 'b': 'Phản ứng tạo khí'})
    scores = index.score('doi don vi')
    assert scores['a'] > scores['b']
    assert set(index.score('zzzz').values()) == {0}
    tied = reciprocal_rank_fusion({'a': 0., 'b': 0.})
    assert tied['a'] == tied['b']
    with pytest.raises(ValueError):
        reciprocal_rank_fusion(scores, {'other': 1.})
    weighted = weighted_reciprocal_rank_fusion(
        {'a': 1., 'b': 0.}, {'a': 0., 'b': 1.}, weights=[.25, .75]
    )
    assert weighted['b'] > weighted['a']
    equal = weighted_reciprocal_rank_fusion(
        {'a': 1., 'b': 0.}, {'a': 0., 'b': 1.}, weights=[1., 1.]
    )
    assert equal == reciprocal_rank_fusion({'a': 1., 'b': 0.}, {'a': 0., 'b': 1.})
    with pytest.raises(ValueError):
        weighted_reciprocal_rank_fusion({'a': 1., 'b': 0.}, {'a': 0., 'b': 1.}, weights=[1.])
    with pytest.raises(ValueError):
        weighted_reciprocal_rank_fusion({'a': 1., 'b': 0.}, weights=[0.])


def test_all_abstained_cannot_promote_or_raise():
    from ml.metrics import summarize, promotion_metrics
    rows = [{'id': 'a', 'text': 'x', 'labels': {'x': 1}},
            {'id': 'b', 'text': 'x', 'labels': {'x': 0}}]
    report = summarize(rows, {'a': {'x': .1}, 'b': {'x': .1}}, .5)
    assert not promotion_metrics(report, {'lexical': report, 'unadapted_encoder': report})['promotable']


@pytest.mark.parametrize('split', ['test', 'sealed_test', 'challenge'])
def test_trainer_rejects_sealed_input_before_model_loading(tmp_path, split):
    from ml.train import run
    data = tmp_path / 'sealed.jsonl'
    data.write_text(json.dumps({'split': split})+'\n')
    with pytest.raises(ValueError, match='keep sealed data separate'):
        run(SimpleNamespace(data=data, device='cpu'))


def test_dev_policy_keeps_safety_constraint_and_is_deterministic():
    rows = [{'id': 'a', 'text': 'x', 'split': 'dev', 'labels': {'x': 1}},
            {'id': 'b', 'text': 'x', 'split': 'dev', 'labels': {'x': 0}}]
    preds = {'a': {'x': .9}, 'b': {'x': .1}}
    policy = fit_policy(rows, preds)
    assert policy['status'] == 'SELECTED'
    assert policy['policy'] == {'threshold': .9, 'accuracy': 1., 'coverage': 1., 'oos': 0.}
    assert policy == fit_policy(rows, preds)


def _admission_fixture(tmp_path, *, content_status='PUBLISHED'):
    from scripts.admit_reviewed_corpus import admit

    content = {
        'id': 'v1',
        'status': content_status,
        'concepts': [
            {'id': 'x', 'title': 'X', 'description': 'Khái niệm X'},
            {'id': 'y', 'title': 'Y', 'description': 'Khái niệm Y'},
        ],
    }
    protocol = {
        'id': 'protocol-test',
        'status': 'READY_FOR_REVIEWED_DATA_NOT_EXECUTABLE_YET',
        'required_splits': {
            'train': {'minimum_observations': 1},
            'dev': {'minimum_observations': 1},
            'sealed_test': {'minimum_in_scope': 1, 'minimum_oos': 1},
            'challenge': {'minimum_observations': 1},
        },
    }
    rights = {
        'right': {
            'status': 'AUTHORIZED',
            'purposes': ['model-training'],
            'evidence_sha256': 'a' * 64,
            'authorizing_party': 'fictional-test-owner',
            'starts_at': '2026-01-01T00:00:00Z',
            'ends_at': '2027-01-01T00:00:00Z',
            'content_versions': ['v1'],
        },
    }
    reviewers = {
        'reviewer-1': {'active': True, 'curriculum_reviewer': True},
        'reviewer-2': {'active': True, 'curriculum_reviewer': True},
    }
    specs = [
        ('train', 'Quan sát thí nghiệm X trong phòng học.', {'x': 1, 'y': 0}, '2026-08-01T00:00:00Z'),
        ('dev', 'Mô tả hiện tượng Y khi thay đổi điều kiện.', {'x': 0, 'y': 1}, '2026-08-02T00:00:00Z'),
        ('sealed_test', 'Đọc bảng số liệu và nhận diện X.', {'x': 1, 'y': 0}, '2026-08-03T00:00:00Z'),
        ('sealed_test', 'Đánh giá tình huống không thuộc X hoặc Y.', {'x': 0, 'y': 0}, '2026-08-04T00:00:00Z'),
        ('challenge', 'Giải thích dự đoán mới về Y sau quan sát.', {'x': 0, 'y': 1}, '2026-09-06T00:00:00Z'),
    ]
    rows = []
    for index, (split, text, labels, authored_at) in enumerate(specs):
        row = {
            'id': f'row-{index}', 'text': text, 'content_version': 'v1', 'rights_id': 'right',
            'author_id': f'author-{index}', 'source_family': f'source-{index}',
            'scenario_family': f'scenario-{index}', 'paraphrase_origin': f'origin-{index}',
            'labels': labels, 'ambiguous': False, 'no_match': not any(labels.values()),
            'generated': False, 'split': split, 'authored_at': authored_at,
            'reviews': [], 'data_origin': 'authentic', 'uncertainty': 'reviewed',
        }
        content_hash = Observation.model_validate(row).review_hash()
        row['reviews'] = [
            {'reviewer_id': reviewer, 'decision': 'agree', 'content_hash': content_hash}
            for reviewer in ['reviewer-1', 'reviewer-2']
        ]
        rows.append(row)
    paths = {}
    for name, value in [('data', rows), ('content', content), ('protocol', protocol), ('rights', rights), ('reviewers', reviewers)]:
        path = tmp_path / f'{name}.json' if name != 'data' else tmp_path / 'data.jsonl'
        if name == 'data':
            path.write_text('\n'.join(json.dumps(row) for row in value) + '\n')
        else:
            path.write_text(json.dumps(value))
        paths[name] = path
    args = SimpleNamespace(
        data=paths['data'], content=paths['content'], protocol=paths['protocol'], rights=paths['rights'],
        reviewers=paths['reviewers'], output=tmp_path / 'admission.json',
        train_dev_output=tmp_path / 'train-dev.jsonl', sealed_manifest_output=tmp_path / 'sealed-manifest.json',
        mode='full', now='2026-09-06T23:00:00+00:00', model_frozen_at='2026-09-05T00:00:00+00:00',
    )
    return admit, args


def test_reviewed_corpus_admission_writes_label_free_sealed_manifest(tmp_path):
    admit, args = _admission_fixture(tmp_path)
    report = admit(args)
    assert report['admitted'] and report['acceptance_eligible']
    saved = json.loads(args.output.read_text())
    assert saved['train_dev_output'] == str(args.train_dev_output)
    assert saved['sealed_manifest_output'] == str(args.sealed_manifest_output)
    train_rows = [json.loads(line) for line in args.train_dev_output.read_text().splitlines()]
    assert {row['split'] for row in train_rows} == {'train', 'dev'}
    manifest = json.loads(args.sealed_manifest_output.read_text())
    assert manifest['status'] == 'CUSTODIAN_WITHHELD_LABELS'
    assert all('text' not in row and 'labels' not in row for row in manifest['rows'])
    assert all(len(row['label_commitment_sha256']) == 64 for row in manifest['rows'])


def test_reviewed_corpus_admission_rejects_unpublished_content(tmp_path):
    admit, args = _admission_fixture(tmp_path, content_status='INTERNAL_DRAFT')
    report = admit(args)
    assert not report['admitted']
    assert 'CONTENT_NOT_PUBLISHED' in {error['code'] for error in report['errors']}


def test_reviewed_corpus_admission_rejects_legacy_test_split(tmp_path):
    admit, args = _admission_fixture(tmp_path)
    rows = [json.loads(line) for line in args.data.read_text().splitlines()]
    rows[0]['split'] = 'test'
    args.data.write_text('\n'.join(json.dumps(row) for row in rows) + '\n')
    report = admit(args)
    assert not report['admitted']
    assert 'UNEXPECTED_SPLIT_FOR_ADMISSION' in {error['code'] for error in report['errors']}


def test_full_reviewed_corpus_requires_label_free_manifest_destination(tmp_path):
    admit, args = _admission_fixture(tmp_path)
    args.sealed_manifest_output = None
    report = admit(args)
    assert not report['admitted']
    assert 'SEALED_MANIFEST_REQUIRED' in {error['code'] for error in report['errors']}


def test_sealed_evaluator_verifies_bindings_without_retuning(tmp_path):
    from scripts.evaluate_sealed_corpus import evaluate

    admit, args = _admission_fixture(tmp_path)
    admission = admit(args)
    rows = [json.loads(line) for line in args.data.read_text().splitlines()]
    sealed_ids = {row['id'] for row in rows if row['split'] in {'sealed_test', 'challenge'}}
    scores = {}
    for row in rows:
        if row['id'] not in sealed_ids:
            continue
        if row['labels']['x']:
            scores[row['id']] = {'x': 0.9, 'y': 0.1}
        elif row['labels']['y']:
            scores[row['id']] = {'x': 0.1, 'y': 0.9}
        else:
            scores[row['id']] = {'x': 0.1, 'y': 0.2}
    checkpoint = 'b' * 64
    predictions = tmp_path / 'predictions.json'
    predictions.write_text(json.dumps({'status': 'FROZEN_MODEL_PREDICTIONS',
                                       'checkpoint_sha256': checkpoint,
                                       'predictions': {name: scores for name in ['trained', 'lexical', 'unadapted_encoder']}}))
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'status': 'FROZEN_DEV_POLICY', 'selection_split': 'dev',
                                  'promotion_allowed': False, 'checkpoint_sha256': checkpoint,
                                  'thresholds': {name: 0.5 for name in ['trained', 'lexical', 'unadapted_encoder']},
                                  'conformal': {name: {'effective_threshold': 0.5, 'max_set_size': 1}
                                                for name in ['trained', 'lexical', 'unadapted_encoder']}}))
    def sha(path):
        import hashlib
        return hashlib.sha256(path.read_bytes()).hexdigest()
    protocol = tmp_path / 'sealed-protocol.json'
    protocol.write_text(json.dumps({'status': 'SEALED_CONFIRMATORY', 'selection_locked': True,
                                    'promotion_allowed': False,
                                    'split': 'all', 'checkpoint_sha256': checkpoint,
                                    'manifest_sha256': sha(args.sealed_manifest_output),
                                    'admission_report_sha256': sha(args.output),
                                    'policy_sha256': sha(policy), 'predictions_sha256': sha(predictions)}))
    result = evaluate(SimpleNamespace(data=args.data, manifest=args.sealed_manifest_output,
                                      admission_report=args.output, predictions=predictions,
                                      policy=policy, protocol=protocol, split='all',
                                      output=tmp_path / 'sealed-evaluation.json'))
    assert result['status'] == 'SEALED_CONFIRMATORY'
    assert result['independent_held_out'] is True
    assert result['raw_fields_included'] is False
    saved = json.loads((tmp_path / 'sealed-evaluation.json').read_text())
    assert 'labels' not in json.dumps(saved)
    assert saved['metrics']['trained']['conformal']['bounded_set_coverage']['estimate'] == 1.0
    assert admission['admitted']
    with pytest.raises(ValueError, match='consumed'):
        evaluate(SimpleNamespace(data=args.data, manifest=args.sealed_manifest_output,
                                 admission_report=args.output, predictions=predictions,
                                 policy=policy, protocol=protocol, split='all',
                                 output=tmp_path / 'renamed-second-evaluation.json'))


def test_sealed_evaluator_rejects_tampered_label_commitment(tmp_path):
    from scripts.evaluate_sealed_corpus import evaluate

    admit, args = _admission_fixture(tmp_path)
    admit(args)
    rows = [json.loads(line) for line in args.data.read_text().splitlines()]
    rows[-1]['labels'] = {'x': 1, 'y': 0}
    rows[-1]['no_match'] = False
    args.data.write_text('\n'.join(json.dumps(row) for row in rows) + '\n')
    with pytest.raises(ValueError, match='Label commitment mismatch'):
        evaluate(SimpleNamespace(data=args.data, manifest=args.sealed_manifest_output,
                                 admission_report=args.output, predictions=tmp_path / 'missing.json',
                                 policy=tmp_path / 'missing-policy.json', protocol=tmp_path / 'missing-protocol.json',
                                 split='all', output=tmp_path / 'sealed-evaluation.json'))


def _ontology_review_fixture(tmp_path, *, mode='train-dev', with_second=False, disagreement=False):
    from scripts.admit_curriculum_ontology import review_content_hash

    ontology = {
        'schema_version': 1,
        'id': 'ontology-test',
        'status': 'DRAFT_PENDING_SUBJECT_REVIEW',
        'curriculum_reference': {'pdf_sha256': 'a' * 64},
        'concepts': [{
            'id': 'khtn8_test_unit', 'official_unit_id': 'test_unit', 'title': 'Đơn vị kiểm thử',
            'description': 'Mô tả đơn vị kiểm thử.', 'official_printed_pages': [43],
            'label_role': 'new_curriculum_candidate',
        }],
    }
    reviewers = {
        'reviewer-1': {'active': True, 'curriculum_reviewer': True},
        'reviewer-2': {'active': True, 'curriculum_reviewer': True},
        'adjudicator': {'active': True, 'curriculum_reviewer': True, 'adjudicator': True},
    }
    row = {
        'id': 'ontology-review-test-v1', 'concept_id': 'khtn8_test_unit', 'official_unit_id': 'test_unit',
        'title': 'Đơn vị kiểm thử', 'draft_description': 'Mô tả đơn vị kiểm thử.',
        'curriculum_pages': [43], 'evidence_status': 'EXACT_PASSAGE_REVIEWED',
        'source_rights_status': 'REFERENCE_ONLY',
        'review_questions': {'scope': 'scope', 'wording': 'wording', 'boundary': 'boundary', 'assessment': 'assessment'},
        'review_1': None, 'review_2': None, 'adjudication': None,
    }

    def review(reviewer_id, decision='approve', scores=None):
        return {
            'reviewer_id': reviewer_id, 'decision': decision,
            'content_hash': review_content_hash(row),
            'evidence': [{
                'source_id': 'moet-khtn8-program-v1', 'source_sha256': 'a' * 64,
                'page': 43, 'span_sha256': 'b' * 64,
            }],
            'scores': scores or {dimension: 'pass' for dimension in ['scope', 'wording', 'boundary', 'assessment']},
            'reviewed_at': '2026-09-06T12:00:00+00:00',
        }

    row['review_1'] = review('reviewer-1')
    if with_second:
        if disagreement:
            row['review_2'] = review('reviewer-2', decision='revise', scores={
                'scope': 'revise', 'wording': 'pass', 'boundary': 'pass', 'assessment': 'pass',
            })
            row['adjudication'] = review('adjudicator')
        else:
            row['review_2'] = review('reviewer-2')
    paths = {}
    paths['ontology'] = tmp_path / 'ontology.json'
    paths['ontology'].write_text(json.dumps(ontology, ensure_ascii=False))
    paths['batch'] = tmp_path / 'ontology-review.jsonl'
    paths['batch'].write_text(json.dumps(row, ensure_ascii=False) + '\n')
    paths['reviewers'] = tmp_path / 'reviewers.json'
    paths['reviewers'].write_text(json.dumps(reviewers))
    paths['output'] = tmp_path / 'ontology-admission.json'
    args = SimpleNamespace(
        draft_ontology=paths['ontology'], review_batch=paths['batch'], reviewers=paths['reviewers'],
        output=paths['output'], mode=mode, scope='all', now=__import__('datetime').datetime.fromisoformat(
            '2026-09-06T23:00:00+00:00'),
    )
    return paths, args


def test_curriculum_ontology_review_admission_accepts_train_dev_review(tmp_path):
    from scripts.admit_curriculum_ontology import admit

    paths, args = _ontology_review_fixture(tmp_path)
    report = admit(args)
    assert report['admitted']
    assert report['status'] == 'REVIEWED_FOR_TRAIN_DEV'
    assert report['training_authorized'] is False
    assert report['promotion_allowed'] is False
    assert json.loads(paths['output'].read_text())['missing_concepts'] == []


def test_curriculum_ontology_sealed_mode_requires_two_independent_reviewers(tmp_path):
    from scripts.admit_curriculum_ontology import admit

    _, args = _ontology_review_fixture(tmp_path, mode='full')
    report = admit(args)
    assert not report['admitted']
    assert {'REVIEW_2_REQUIRED', 'SEALED_REVIEW_MISSING'} <= {error['code'] for error in report['errors']}


def test_curriculum_ontology_sealed_mode_records_adjudication_and_accepts(tmp_path):
    from scripts.admit_curriculum_ontology import admit

    _, args = _ontology_review_fixture(tmp_path, mode='full', with_second=True, disagreement=True)
    report = admit(args)
    assert report['admitted']
    assert report['status'] == 'REVIEWED_FOR_SEALED_USE'


def test_curriculum_ontology_rejects_unbound_or_unreviewed_rows(tmp_path):
    from scripts.admit_curriculum_ontology import admit

    paths, args = _ontology_review_fixture(tmp_path)
    row = json.loads(paths['batch'].read_text())
    row['evidence_status'] = 'REFERENCE_ONLY'
    row['review_1']['content_hash'] = 'c' * 64
    paths['batch'].write_text(json.dumps(row) + '\n')
    report = admit(args)
    codes = {error['code'] for error in report['errors']}
    assert {'EXACT_EVIDENCE_NOT_RECORDED', 'REVIEW_CONTENT_HASH_MISMATCH'} <= codes


def test_curriculum_ontology_does_not_admit_a_reject_without_adjudication(tmp_path):
    from scripts.admit_curriculum_ontology import admit

    paths, args = _ontology_review_fixture(tmp_path)
    row = json.loads(paths['batch'].read_text())
    row['review_1']['decision'] = 'reject'
    row['review_1']['scores'] = {dimension: 'fail' for dimension in ['scope', 'wording', 'boundary', 'assessment']}
    paths['batch'].write_text(json.dumps(row) + '\n')
    report = admit(args)
    assert not report['admitted']
    assert 'REVIEW_NOT_APPROVED' in {error['code'] for error in report['errors']}


def _prototype_admission_fixture(tmp_path, *, with_reviews=True, with_rights=True):
    from scripts.admit_prototype_catalog import prototype_content_hash

    revision_hash = 'c' * 64
    source_id = 'source-test-1'
    source_register = {
        'id': 'source-register-test',
        'sources': [{
            'id': source_id,
            'revision_content_sha256': revision_hash,
            'training_eligible': True,
        }],
    }
    source_register_path = tmp_path / 'source-register.json'
    source_register_path.write_text(json.dumps(source_register))
    prototype = {
        'text': 'Đoạn trích kiểm thử về hiện tượng khoa học.',
        'source_id': source_id,
        'revision_content_sha256': revision_hash,
        'title': 'Nguồn kiểm thử',
        'reviewed': True,
    }
    catalog = {
        'id': 'catalog-test',
        'status': 'EXPERIMENTAL_TEST_CATALOG',
        'promotion_allowed': False,
        'source_register_id': source_register['id'],
        'source_register_sha256': __import__('hashlib').sha256(source_register_path.read_bytes()).hexdigest(),
        'prototypes': {'concept_test': {'external_prototypes': [prototype]}},
    }
    catalog_path = tmp_path / 'catalog.json'
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False))

    reviewers = {
        'reviewer-1': {'active': True, 'curriculum_reviewer': True},
        'reviewer-2': {'active': True, 'curriculum_reviewer': True},
    }
    reviewers_path = tmp_path / 'reviewers.json'
    reviewers_path.write_text(json.dumps(reviewers))
    rights = {}
    if with_rights:
        rights = {source_id: {
            'status': 'AUTHORIZED',
            'purposes': ['retrieval-catalog', 'model-serving'],
            'evidence_sha256': 'd' * 64,
            'revision_content_sha256s': [revision_hash],
        }}
    rights_path = tmp_path / 'rights.json'
    rights_path.write_text(json.dumps(rights))
    review_batch_path = tmp_path / 'review-batch.jsonl'
    if with_reviews:
        content_hash = prototype_content_hash('catalog-test', 'concept_test', 0, prototype)

        def review(reviewer_id):
            return {
                'reviewer_id': reviewer_id,
                'decision': 'approve',
                'content_hash': content_hash,
                'scores': {
                    'factual_accuracy': 'pass',
                    'curriculum_alignment': 'pass',
                    'retrieval_suitability': 'pass',
                },
                'evidence': [{
                    'source_id': source_id,
                    'revision_content_sha256': revision_hash,
                    'span_sha256': 'e' * 64,
                }],
                'reviewed_at': '2026-09-06T12:00:00+00:00',
            }

        row = {
            'id': 'prototype-review-test',
            'catalog_id': 'catalog-test',
            'concept_id': 'concept_test',
            'prototype_index': 0,
            'text_sha256': __import__('hashlib').sha256(prototype['text'].encode('utf-8')).hexdigest(),
            'review_1': review('reviewer-1'),
            'review_2': review('reviewer-2'),
        }
        review_batch_path.write_text(json.dumps(row, ensure_ascii=False) + '\n')
    else:
        review_batch_path.write_text('')
    output_path = tmp_path / 'prototype-admission.json'
    args = SimpleNamespace(
        catalog=catalog_path,
        source_register=source_register_path,
        review_batch=review_batch_path,
        reviewers=reviewers_path,
        rights=rights_path,
        output=output_path,
        now=__import__('datetime').datetime.fromisoformat('2026-09-06T23:00:00+00:00'),
    )
    return args


def test_prototype_catalog_admission_accepts_two_reviews_and_explicit_rights(tmp_path):
    from scripts.admit_prototype_catalog import admit

    args = _prototype_admission_fixture(tmp_path)
    report = admit(args)
    assert report['admitted']
    assert report['status'] == 'ADMITTED_REVIEWED_CATALOG'
    assert report['reviewed_prototype_count'] == 1
    assert report['promotion_allowed'] is False


def test_prototype_catalog_admission_rejects_missing_rights_and_reviews(tmp_path):
    from scripts.admit_prototype_catalog import admit

    args = _prototype_admission_fixture(tmp_path, with_reviews=False, with_rights=False)
    report = admit(args)
    codes = {error['code'] for error in report['errors']}
    assert not report['admitted']
    assert {'RIGHTS_MISSING', 'REVIEW_1_REQUIRED', 'REVIEW_2_REQUIRED'} <= codes
    assert report['reviewed_prototype_count'] == 0


def test_prototype_catalog_admission_rejects_tampered_text_binding(tmp_path):
    from scripts.admit_prototype_catalog import admit

    args = _prototype_admission_fixture(tmp_path)
    catalog = json.loads(args.catalog.read_text())
    catalog['prototypes']['concept_test']['external_prototypes'][0]['text'] = 'Nội dung đã bị thay đổi.'
    args.catalog.write_text(json.dumps(catalog, ensure_ascii=False))
    report = admit(args)
    codes = {error['code'] for error in report['errors']}
    assert not report['admitted']
    assert {'REVIEW_IDENTITY_MISMATCH', 'REVIEW_CONTENT_HASH_MISMATCH'} <= codes


def test_prototype_catalog_admission_rejects_unknown_review_target(tmp_path):
    from scripts.admit_prototype_catalog import admit

    args = _prototype_admission_fixture(tmp_path)
    row = json.loads(args.review_batch.read_text())
    row['concept_id'] = 'concept_not_in_catalog'
    args.review_batch.write_text(json.dumps(row) + '\n')
    report = admit(args)
    assert not report['admitted']
    assert 'REVIEW_TARGET_UNKNOWN' in {error['code'] for error in report['errors']}


def test_teacher_review_packet_withholds_labels_and_binds_source_metadata(tmp_path):
    from scripts.prepare_teacher_review_batch import _label_commitment, prepare

    data_rows = []
    for split in ['train', 'dev']:
        data_rows.append({
            'id': f'obs-{split}', 'text': f'Quan sát hiện tượng X trong phiếu {split}.',
            'content_version': 'content-v1', 'labels': {'x': 1, 'y': 0}, 'no_match': False,
            'data_origin': 'source-derived', 'generated': True, 'split': split,
            'source_pages': ['source-x'], 'source_family': 'source-x',
            'scenario_family': f'scenario-{split}',
        })
    data = tmp_path / 'data.jsonl'
    data.write_text('\n'.join(json.dumps(row, ensure_ascii=False) for row in data_rows) + '\n')
    content = tmp_path / 'content.json'
    content.write_text(json.dumps({'id': 'content-v1', 'status': 'DRAFT_PENDING_SUBJECT_REVIEW',
                                   'concepts': [{'id': 'x'}, {'id': 'y'}]}))
    ontology = tmp_path / 'ontology.json'
    ontology.write_text(json.dumps({'id': 'ontology-v1', 'status': 'DRAFT_PENDING_SUBJECT_REVIEW',
                                    'concepts': [
                                        {'id': 'x', 'label_role': 'new_curriculum_candidate'},
                                        {'id': 'y', 'label_role': 'legacy'},
                                    ]}))
    source_register = tmp_path / 'source-register.json'
    source_register.write_text(json.dumps({
        'id': 'sources-v1', 'status': 'CANDIDATE_REVIEW_PENDING', 'sources': [{
            'id': 'source-x', 'title': 'Nguồn X', 'url': 'https://example.test/x',
            'license': 'PENDING', 'revision_content_sha256': 'a' * 64,
            'training_eligible': False, 'redistribution': 'PENDING',
        }],
    }))
    output = tmp_path / 'packet.jsonl'
    manifest = tmp_path / 'manifest.json'
    args = type('Args', (), {
        'data': data, 'content': content, 'ontology': ontology,
        'source_register': source_register, 'output': output, 'manifest': manifest,
        'packet_id': 'packet-v1', 'per_concept': 2,
    })()
    packet, _ = prepare(args)
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert packet['status'] == 'PENDING_HUMAN_REVIEW'
    assert len(rows) == 2
    assert {row['proposed_split'] for row in rows} == {'train', 'dev'}
    assert all('labels' not in row and 'no_match' not in row for row in rows)
    assert all({option['id'] for option in row['concept_options']} == {'x', 'y'} for row in rows)
    assert all(row['source_evidence'][0]['rights_status'] == 'CANDIDATE_METADATA_ONLY' for row in rows)
    committed = json.loads(manifest.read_text())['rows']
    expected = {_label_commitment(row) for row in data_rows}
    assert {row['label_commitment_sha256'] for row in committed} == expected


def test_teacher_review_packet_rejects_non_candidate_source_register(tmp_path):
    from scripts.prepare_teacher_review_batch import prepare

    data = tmp_path / 'data.jsonl'
    data.write_text(json.dumps({'id': 'obs', 'text': 'X', 'content_version': 'v',
                                'labels': {'x': 1}, 'no_match': False,
                                'data_origin': 'source-derived', 'generated': True, 'split': 'train',
                                'source_pages': ['s'], 'source_family': 's'}) + '\n')
    content = tmp_path / 'content.json'
    content.write_text(json.dumps({'id': 'v', 'status': 'DRAFT_PENDING_SUBJECT_REVIEW', 'concepts': [{'id': 'x'}]}))
    ontology = tmp_path / 'ontology.json'
    ontology.write_text(json.dumps({'id': 'o', 'status': 'DRAFT_PENDING_SUBJECT_REVIEW',
                                    'concepts': [{'id': 'x', 'label_role': 'new_curriculum_candidate'}]}))
    source_register = tmp_path / 'sources.json'
    source_register.write_text(json.dumps({'id': 's', 'status': 'AUTHORIZED', 'sources': []}))
    args = type('Args', (), {
        'data': data, 'content': content, 'ontology': ontology,
        'source_register': source_register, 'output': tmp_path / 'packet', 'manifest': tmp_path / 'manifest',
        'packet_id': 'packet-v1', 'per_concept': 1,
    })()
    with pytest.raises(ValueError, match='candidate review register'):
        prepare(args)


def _completed_teacher_review_fixture(tmp_path):
    from scripts.prepare_teacher_review_batch import _label_commitment
    from scripts.admit_teacher_review_batch import _packet_row_hash

    candidate = {
        'id': 'obs-train', 'text': 'Quan sát hiện tượng X trong phiếu train.',
        'content_version': 'content-v1', 'rights_id': 'candidate-right',
        'author_id': 'source-author', 'source_family': 'source-x',
        'scenario_family': 'scenario-x', 'paraphrase_origin': 'origin-x',
        'source_pages': ['source-x'], 'labels': {'x': 1, 'y': 0},
        'ambiguous': False, 'no_match': False, 'noisy': False, 'generated': True,
        'split': 'train', 'authored_at': '2026-01-01T00:00:00+00:00',
        'reviews': [], 'adjudication': None, 'data_origin': 'source-derived',
        'evidence_ids': ['source-x:revision:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'],
        'plausible_hypotheses': [], 'diagnostic_check': None, 'practice_plan': None,
        'acceptable_conclusion': None, 'uncertainty': 'candidate',
    }
    data = tmp_path / 'candidate.jsonl'
    data.write_text(json.dumps(candidate, ensure_ascii=False) + '\n')
    options = [
        {'id': 'x', 'title': 'X', 'description': 'Khái niệm X'},
        {'id': 'y', 'title': 'Y', 'description': 'Khái niệm Y'},
    ]
    packet_row = {
        'packet_row_id': 'packet-v1:0000', 'observation_id': candidate['id'],
        'text': candidate['text'], 'content_id': 'content-v1', 'proposed_split': 'train',
        'concept_options': options,
        'source_evidence': [{'source_id': 'source-x', 'title': 'Nguồn X', 'url': 'https://example.test/x',
                             'license': 'PENDING', 'license_url': None,
                             'revision_content_sha256': 'a' * 64, 'revision_id': 1,
                             'training_eligible_in_candidate_register': False,
                             'redistribution_status': 'PENDING', 'rights_status': 'CANDIDATE_METADATA_ONLY'}],
        'review_questions': ['Which concept is supported?'], 'review_1': None,
        'review_2': None, 'adjudication': None,
    }
    packet_row['review_1'] = {
        'reviewer_id': 'reviewer-1', 'packet_row_hash': _packet_row_hash(packet_row),
        'decision': 'approve', 'selected_concept_ids': ['x'],
        'evidence': [{'source_id': 'source-x', 'revision_content_sha256': 'a' * 64, 'span_sha256': 'b' * 64}],
        'reviewed_at': '2026-09-06T12:00:00+00:00',
    }
    packet = tmp_path / 'packet.jsonl'
    packet.write_text(json.dumps(packet_row, ensure_ascii=False) + '\n')
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({
        'status': 'CUSTODIAN_WITHHELD_LABEL_COMMITMENTS',
        'packet_sha256': __import__('hashlib').sha256(packet.read_bytes()).hexdigest(),
        'data_sha256': __import__('hashlib').sha256(data.read_bytes()).hexdigest(),
        'rows': [{'packet_row_id': packet_row['packet_row_id'], 'observation_id': candidate['id'],
                  'label_commitment_sha256': _label_commitment(candidate),
                  'source_family': candidate['source_family'], 'scenario_family': candidate['scenario_family']}],
    }))
    content = tmp_path / 'content.json'
    content.write_text(json.dumps({'id': 'content-v1', 'status': 'DRAFT_PENDING_SUBJECT_REVIEW',
                                   'concepts': options}, ensure_ascii=False))
    protocol = tmp_path / 'protocol.json'
    protocol.write_text(json.dumps({'id': 'protocol-v1', 'status': 'READY_FOR_REVIEWED_DATA_NOT_EXECUTABLE_YET'}))
    reviewers = tmp_path / 'reviewers.json'
    reviewers.write_text(json.dumps({'reviewer-1': {'active': True, 'curriculum_reviewer': True}}))
    args = type('Args', (), {
        'packet': packet, 'manifest': manifest, 'candidate_data': data, 'content': content,
        'protocol': protocol, 'reviewers': reviewers, 'rights': None,
        'output': tmp_path / 'report.json', 'train_dev_output': None,
        'mode': 'review-only', 'now': __import__('datetime').datetime.fromisoformat('2026-09-06T23:00:00+00:00'),
    })()
    return args, packet, manifest


def test_completed_teacher_review_packet_is_validated_without_authorizing_training(tmp_path):
    from scripts.admit_teacher_review_batch import validate_packet

    args, _, _ = _completed_teacher_review_fixture(tmp_path)
    report = validate_packet(args)
    assert report['status'] == 'REVIEWED_PENDING_ADMISSION'
    assert not report['admitted']
    assert report['training_authorized'] is False
    assert report['reviewed_rows'] == 1
    assert report['errors'] == []


def test_teacher_review_admission_rejects_tampered_packet_hash(tmp_path):
    from scripts.admit_teacher_review_batch import validate_packet

    args, packet, _ = _completed_teacher_review_fixture(tmp_path)
    row = json.loads(packet.read_text())
    row['text'] = 'Nội dung đã bị thay đổi.'
    packet.write_text(json.dumps(row, ensure_ascii=False) + '\n')
    report = validate_packet(args)
    assert report['status'] == 'REJECTED'
    assert 'PACKET_HASH_MISMATCH' in {error['code'] for error in report['errors']}


def test_teacher_review_admission_rejects_tampered_candidate_label_commitment(tmp_path):
    from scripts.admit_teacher_review_batch import validate_packet

    args, _, _ = _completed_teacher_review_fixture(tmp_path)
    candidate_path = args.candidate_data
    candidate = json.loads(candidate_path.read_text())
    candidate['labels'] = {'x': 0, 'y': 1}
    candidate_path.write_text(json.dumps(candidate, ensure_ascii=False) + '\n')
    manifest = json.loads(args.manifest.read_text())
    manifest['data_sha256'] = __import__('hashlib').sha256(candidate_path.read_bytes()).hexdigest()
    args.manifest.write_text(json.dumps(manifest))
    report = validate_packet(args)
    assert report['status'] == 'REJECTED'
    assert 'CANDIDATE_LABEL_COMMITMENT_MISMATCH' in {error['code'] for error in report['errors']}


def test_teacher_review_admit_mode_fails_closed_on_draft_generated_rows(tmp_path):
    from scripts.admit_teacher_review_batch import validate_packet

    args, _, _ = _completed_teacher_review_fixture(tmp_path)
    args.mode = 'admit'
    args.rights = tmp_path / 'rights.json'
    args.rights.write_text('{}')
    report = validate_packet(args)
    codes = {error['code'] for error in report['errors']}
    assert report['status'] == 'REJECTED'
    assert {'CONTENT_NOT_PUBLISHED', 'GENERATED_ROWS_NOT_ADMISSIBLE', 'RIGHTS_UNVERIFIED'} <= codes
