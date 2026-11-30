const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const L = require(path.join(__dirname, '..', '..', 'web', 'pre_card_logic.js'));

function record(overrides = {}) {
  return Object.assign({
    id: 'rec-1',
    recommendation_sha256: 'a'.repeat(64),
    primary: {
      candidate_id: 'A', strategy: 'FIVE_E_LAB_POE', framework: 'FIVE_E', score: 123,
      reasons: [{ code: 'PEDAGOGICAL_FIT', text_vi: 'r1' }, { code: 'FEASIBLE_CONTEXT', text_vi: 'r2' },
                { code: 'EXTRA', text_vi: 'r3' }],
    },
    pruned: [{ candidate_id: 'F', reason_codes: ['TIME_MINIMUM'], context_fields: ['duration_minutes'] }],
    fallback: {
      status: 'AVAILABLE', trigger: 'STUDENT_KITS_UNAVAILABLE',
      candidate: { candidate_id: 'B', strategy: 'POE_DEMO', grouping: { mode: 'PAIR', group_sizes: [2, 2] } },
      resolved_context: { context: { inventory: [{ resource_id: 'demo-kit', count: 1 }] } },
    },
    resolved_context: { context: { class_size: 32 }, overrides: { equipment_tier: 'TEACHER_DEMO_ONLY' },
                        context_sha256: 'c'.repeat(64) },
  }, overrides);
}

test('card view preserves server score and never exposes confidence', () => {
  const view = L.cardView(record());
  assert.strictEqual(view.default_score, 123);
  assert.strictEqual(view.primary.score, 123);
  assert.strictEqual(view.primary.first_two_reasons.length, 2);
  assert.deepStrictEqual(view.pruned, record().pruned);
  assert.strictEqual(view.plan_b.available, true);
  assert.deepStrictEqual(view.plan_b.inventory, [{ resource_id: 'demo-kit', count: 1 }]);
  assert.strictEqual(view.plan_b.grouping.mode, 'PAIR');
  assert.strictEqual(view.chips.length, 1);
  assert.strictEqual(view.chips[0].field, 'equipment_tier');
  assert.strictEqual(view.chips[0].clear_action, 'CLEAR_OVERRIDE');
  assert.strictEqual(view.utility_label, 'utility');
  assert.ok(!JSON.stringify(view).toLowerCase().includes('confidence'));
});

test('absent fallback is disabled with explanation', () => {
  const view = L.cardView(record({
    fallback: { status: 'UNAVAILABLE', candidate: null, unavailable_reason: 'NO_FEASIBLE_REASON' },
  }));
  assert.strictEqual(view.plan_b.available, false);
  assert.strictEqual(view.plan_b.control.disabled, true);
  assert.strictEqual(view.plan_b.control.explanation, 'NO_FEASIBLE_REASON');
});

test('stale success error and loading commits are rejected', () => {
  const controller = L.createController({ tenant: 't', class_id: 'A', concept_id: 'k' });
  const token = controller.begin('r1');
  controller.bump({ profile_revision: 2 });
  assert.strictEqual(controller.commitSuccess(token, record()).reason, 'STALE');
  assert.strictEqual(controller.commitError(token, 'ERROR').reason, 'STALE');
  assert.strictEqual(controller.commitLoading(token).reason, 'STALE');
  assert.strictEqual(controller.state, L.CARD_STATES.EMPTY);
});

test('same class A to B to A still fences the first A response', () => {
  const controller = L.createController({ class_id: 'A' });
  const tokenA1 = controller.begin('rA1');
  controller.bump({ class_id: 'B' });
  const tokenB = controller.begin('rB');
  controller.bump({ class_id: 'A' });
  const tokenA2 = controller.begin('rA2');
  assert.strictEqual(controller.commitSuccess(tokenA1, record()).reason, 'STALE');
  assert.strictEqual(controller.commitSuccess(tokenB, record()).reason, 'STALE');
  assert.strictEqual(controller.commitSuccess(tokenA2, record()).committed, true);
  assert.strictEqual(controller.epoch, 2);
});

test('logout increments epoch and clears dependent state', () => {
  const controller = L.createController({ class_id: 'A', concept_id: 'k' });
  const token = controller.begin('r1');
  controller.commitSuccess(token, record());
  assert.ok(controller.card);
  controller.initReview(3, 'b'.repeat(64));
  controller.toggleCheck('safety', 'user-1', '2026-09-11T00:00:00Z');
  const epoch = controller.epoch;
  controller.logout();
  assert.strictEqual(controller.epoch, epoch + 1);
  assert.strictEqual(controller.card, null);
  assert.strictEqual(controller.review.revision, null);
  assert.strictEqual(controller.commitSuccess(token, record()).reason, 'STALE');
});

test('clear override request invalidates the prior selection', () => {
  const controller = L.createController({ class_id: 'A' });
  const token = controller.begin('r1');
  controller.commitSuccess(token, record());
  assert.ok(controller.select('rec-1', 'a'.repeat(64), 'PRIMARY'));
  const request = L.clearOverrideRequest();
  assert.strictEqual(request.invalidate, 'SELECTION');
  controller.clearOverride();
  assert.strictEqual(controller.selection, null);
  assert.strictEqual(controller.context.override_digest, '');
  assert.ok(controller.epoch > 0);
});

test('review checks are explicit and reset after a context change', () => {
  const controller = L.createController({ class_id: 'A' });
  controller.initReview(4, 'd'.repeat(64));
  assert.strictEqual(controller.reviewComplete(), false);
  assert.strictEqual(controller.toggleCheck('safety', 'rev-1', '2026-09-11T00:00:00Z').records.safety.actor, 'rev-1');
  for (const key of L.REVIEW_CHECKS) {
    if (key !== 'safety') controller.toggleCheck(key, 'rev-1', '2026-09-11T00:00:01Z');
  }
  assert.strictEqual(controller.reviewComplete(), true);
  const payload = controller.reviewPayload();
  assert.strictEqual(payload.expected_revision, 4);
  assert.strictEqual(payload.content_sha256, 'd'.repeat(64));
  assert.deepStrictEqual(Object.keys(payload.checks).sort(), [...L.REVIEW_CHECKS].sort());
  assert.strictEqual(payload.checks.safety, true);
  controller.bump({ source_revision: 9 });
  assert.strictEqual(controller.review.revision, null);
  assert.strictEqual(controller.reviewComplete(), false);
  assert.strictEqual(controller.toggleCheck('safety', 'rev-1', 'now'), null);
});

test('override digest changes when overrides change', () => {
  assert.notStrictEqual(L.overrideDigest({ equipment_tier: 'A' }), L.overrideDigest({}));
  assert.strictEqual(L.overrideDigest({ equipment_tier: 'A', pace: 'FAST' }),
    L.overrideDigest({ pace: 'FAST', equipment_tier: 'A' }));
});

test('captured poll and artifact tokens are fenced by epoch and context', () => {
  const controller = L.createController({ class_id: 'A' });
  const token = controller.capture('poll-1');
  assert.strictEqual(controller.matches(token), true);
  controller.bump({ class_id: 'B' });
  assert.strictEqual(controller.matches(token), false);
  const second = controller.capture('poll-2');
  assert.strictEqual(controller.matches(token), false);
  assert.strictEqual(controller.matches(second), true);
});
