(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.PreCardLogic = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  const CARD_STATES = Object.freeze({
    EMPTY: 'EMPTY', LOADING: 'LOADING', READY: 'READY', STALE: 'STALE',
    NO_FEASIBLE: 'NO_FEASIBLE', ERROR: 'ERROR',
  });
  const REVIEW_CHECKS = Object.freeze(['curriculum', 'pedagogy', 'logistics', 'differentiation', 'safety']);
  const CHOICES = Object.freeze(['PRIMARY', 'FALLBACK']);

  function normalizeContext(meta) {
    const source = meta || {};
    return {
      session_generation: source.session_generation == null ? 0 : source.session_generation,
      tenant: source.tenant == null ? null : source.tenant,
      class_id: source.class_id == null ? null : source.class_id,
      concept_id: source.concept_id == null ? null : source.concept_id,
      profile_revision: source.profile_revision == null ? null : source.profile_revision,
      source_revision: source.source_revision == null ? null : source.source_revision,
      override_digest: source.override_digest == null ? '' : source.override_digest,
    };
  }

  function sameContext(left, right) {
    return JSON.stringify(normalizeContext(left)) === JSON.stringify(normalizeContext(right));
  }

  function overrideDigest(overrides) {
    const keys = Object.keys(overrides || {}).sort();
    return keys.map((key) => `${key}=${String(overrides[key])}`).join('|');
  }

  function overrideChips(overrides) {
    return Object.keys(overrides || {}).sort().map((field) => ({
      field, value: overrides[field], clear_action: 'CLEAR_OVERRIDE',
    }));
  }

  function cardView(record) {
    const source = record || {};
    const chosen = source.primary || null;
    const reasons = (chosen && chosen.reasons) || [];
    const fallback = source.fallback || {};
    const fallbackContext = fallback.resolved_context || {};
    const available = fallback.status === 'AVAILABLE' && Boolean(fallback.candidate);
    const explanation = fallback.unavailable_reason || fallback.reason ||
      'Chưa xác minh đủ thiết bị cho phương án dự phòng.';
    const resolved = source.resolved_context || {};
    return {
      recommendation_id: source.id || null,
      recommendation_sha256: source.recommendation_sha256 || null,
      default_choice: chosen ? 'PRIMARY' : (available ? 'FALLBACK' : null),
      default_score: chosen ? chosen.score : null,
      primary: chosen ? {
        candidate_id: chosen.candidate_id,
        strategy: chosen.strategy,
        framework: chosen.framework,
        score: chosen.score,
        reasons: reasons.slice(),
        first_two_reasons: reasons.slice(0, 2),
      } : null,
      pruned: (source.pruned || []).map((item) => ({
        candidate_id: item.candidate_id,
        reason_codes: (item.reason_codes || []).slice(),
        context_fields: (item.context_fields || []).slice(),
      })),
      plan_b: {
        available,
        trigger: fallback.trigger || null,
        unavailable_reason: fallback.unavailable_reason || fallback.reason || null,
        candidate_id: available ? fallback.candidate.candidate_id : null,
        strategy: available ? fallback.candidate.strategy : null,
        inventory: (fallbackContext.context && fallbackContext.context.inventory) || [],
        grouping: available ? fallback.candidate.grouping || null : null,
        control: {
          disabled: !available,
          label: available ? 'Chọn phương án B' : 'Phương án B không khả dụng',
          explanation: available ? '' : explanation,
        },
      },
      chips: overrideChips(resolved.overrides),
      resolved: resolved.context || {},
      resolved_context_sha256: resolved.context_sha256 || null,
      field_sources: resolved.field_sources || [],
      utility_label: 'utility',
    };
  }

  function emptyReview() {
    return { revision: null, content_sha256: null, checks: {}, records: {} };
  }

  function createController(meta) {
    const controller = {
      epoch: 0,
      context: normalizeContext(meta),
      state: CARD_STATES.EMPTY,
      requestId: null,
      token: null,
      card: null,
      selection: null,
      review: emptyReview(),
      history: [],
      lastError: null,
    };

    function clearDependents(nextState) {
      controller.card = null;
      controller.selection = null;
      controller.review = emptyReview();
      controller.token = null;
      controller.requestId = null;
      controller.state = nextState;
    }

    controller.bump = function bump(patch) {
      controller.epoch += 1;
      controller.context = normalizeContext(Object.assign({}, controller.context, patch || {}));
      clearDependents(CARD_STATES.EMPTY);
      return controller.epoch;
    };

    controller.logout = function logout() {
      controller.epoch += 1;
      controller.context = normalizeContext(Object.assign({}, controller.context, {
        session_generation: controller.context.session_generation + 1,
        class_id: null, concept_id: null, override_digest: '',
      }));
      clearDependents(CARD_STATES.EMPTY);
      return controller.epoch;
    };

    controller.begin = function begin(requestId) {
      controller.requestId = requestId;
      const token = {
        epoch: controller.epoch,
        context: Object.assign({}, controller.context),
        request_id: requestId,
      };
      controller.token = token;
      controller.state = CARD_STATES.LOADING;
      return token;
    };

    controller.isActive = function isActive(token) {
      return Boolean(token) && token.epoch === controller.epoch &&
        token.request_id === controller.requestId && sameContext(token.context, controller.context);
    };

    controller.capture = function capture(requestId) {
      controller.requestId = requestId;
      return { epoch: controller.epoch, context: Object.assign({}, controller.context), request_id: requestId };
    };

    controller.matches = controller.isActive;

    function stale() { return { committed: false, reason: 'STALE' }; }

    controller.commitLoading = function commitLoading(token) {
      if (!controller.isActive(token)) return stale();
      controller.state = CARD_STATES.LOADING;
      return { committed: true, state: controller.state };
    };

    controller.commitSuccess = function commitSuccess(token, record) {
      if (!controller.isActive(token)) return stale();
      if (!record || !record.primary) {
        controller.card = null;
        controller.state = CARD_STATES.NO_FEASIBLE;
      } else {
        controller.card = cardView(record);
        controller.state = CARD_STATES.READY;
      }
      controller.history.push({ request_id: token.request_id, epoch: token.epoch, state: controller.state });
      return { committed: true, state: controller.state };
    };

    controller.commitError = function commitError(token, code) {
      if (!controller.isActive(token)) return stale();
      controller.lastError = code || 'ERROR';
      controller.card = null;
      controller.state = code === 'NO_FEASIBLE_STRATEGY' ? CARD_STATES.NO_FEASIBLE : CARD_STATES.ERROR;
      return { committed: true, state: controller.state };
    };

    controller.select = function select(recommendationId, sha, choice) {
      if (controller.state !== CARD_STATES.READY || !controller.card) return null;
      if (controller.card.recommendation_id !== recommendationId) return null;
      if (controller.card.recommendation_sha256 !== sha) return null;
      if (CHOICES.indexOf(choice) < 0) return null;
      if (choice === 'FALLBACK' && !controller.card.plan_b.available) return null;
      controller.selection = { recommendation_id: recommendationId, recommendation_sha256: sha, choice };
      return controller.selection;
    };

    controller.clearOverride = function clearOverride() {
      controller.selection = null;
      controller.card = null;
      controller.review = emptyReview();
      return controller.bump({ override_digest: '' });
    };

    controller.initReview = function initReview(revision, contentSha) {
      const checks = {};
      for (const key of REVIEW_CHECKS) checks[key] = false;
      controller.review = { revision, content_sha256: contentSha, checks, records: {} };
      return controller.review;
    };

    controller.toggleCheck = function toggleCheck(key, actor, at) {
      if (REVIEW_CHECKS.indexOf(key) < 0 || !controller.review || controller.review.revision == null) return null;
      controller.review.checks[key] = true;
      controller.review.records[key] = {
        actor: actor == null ? null : actor,
        revision: controller.review.revision,
        content_sha256: controller.review.content_sha256,
        at: at == null ? null : at,
      };
      return controller.review;
    };

    controller.reviewComplete = function reviewComplete() {
      return REVIEW_CHECKS.every((key) => controller.review.checks[key] === true);
    };

    controller.reviewPayload = function reviewPayload() {
      const checks = {};
      for (const key of REVIEW_CHECKS) checks[key] = controller.review.checks[key] === true;
      return {
        expected_revision: controller.review.revision,
        content_sha256: controller.review.content_sha256,
        checks,
      };
    };

    return controller;
  }

  function clearOverrideRequest() {
    return { action: 'REQUEST_DEFAULT', overrides: {}, invalidate: 'SELECTION' };
  }

  return {
    CARD_STATES, REVIEW_CHECKS, CHOICES,
    normalizeContext, sameContext, overrideDigest, overrideChips, cardView,
    createController, clearOverrideRequest,
  };
});
