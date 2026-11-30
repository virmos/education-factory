// Small, dependency-free clock for teacher workflow instrumentation.
// Active time excludes a hidden/background tab; elapsed time does not.
export function createTaskClock({now = () => performance.now(), wallNow = () => Date.now(), isVisible = () => document.visibilityState !== 'hidden'} = {}) {
  const clocks = new Map();

  function start(key) {
    if (!key || clocks.has(key)) return false;
    const tick = now();
    clocks.set(key, {startedAt: tick, wallStartedAt: wallNow(), activeMs: 0, visibleAt: isVisible() ? tick : null});
    return true;
  }

  function visibilityChanged() {
    const tick = now();
    for (const clock of clocks.values()) {
      if (isVisible()) {
        if (clock.visibleAt === null) clock.visibleAt = tick;
      } else if (clock.visibleAt !== null) {
        clock.activeMs += Math.max(0, tick - clock.visibleAt);
        clock.visibleAt = null;
      }
    }
  }

  function finish(key) {
    const clock = clocks.get(key);
    if (!clock) return null;
    const tick = now();
    const activeMs = clock.activeMs + (clock.visibleAt === null ? 0 : Math.max(0, tick - clock.visibleAt));
    const activeRounded = Math.max(0, Math.round(activeMs));
    // performance.now() and Date.now() have separate clocks and can round in
    // opposite directions by a millisecond. Preserve the invariant that the
    // wall-clock envelope is never shorter than the active portion.
    const elapsedRounded = Math.max(0, Math.round(wallNow() - clock.wallStartedAt));
    clocks.delete(key);
    return {
      active_ms: activeRounded,
      elapsed_ms: Math.max(activeRounded, elapsedRounded),
    };
  }

  return {start, finish, visibilityChanged, has: key => clocks.has(key), clear: () => clocks.clear()};
}
