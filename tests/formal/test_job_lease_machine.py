"""Formal concurrency target: the job lease and fencing protocol.

The property under test is fencing. Once a worker loses its lease, no later
write from that worker may be published. ``khtn.persistence.jobs.fence`` compares
the lease token, so a second claim must invalidate the first worker's snapshot
even though the row is still ``RUNNING``.

Design note: every rule is unconditional and guards internally. Hypothesis
computes the rule set once per state machine class, so a ``@precondition`` whose
predicate reads database-derived state makes the number of available rules differ
between the run and its shrink replay, which Hypothesis reports as a flaky
strategy. Guards inside the rule keep the rule set stable while still exercising
every branch.
"""
from __future__ import annotations

import pytest

pytest.importorskip("hypothesis", reason="Phase 2 dependency: hypothesis")

from hypothesis import HealthCheck, settings
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from khtn.domain.errors import DomainError
from khtn.persistence import jobs

SETTINGS = settings(
    max_examples=100,
    stateful_step_count=12,
    deadline=None,
    derandomize=False,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)


@pytest.mark.parametrize("attempts", [1, 2, 3])
def test_fencing_is_monotonic(pg_app, attempts):
    """Direct property: a stale snapshot is refused after every reclaim.

    This is the primary oracle, deterministic on purpose. The state machine
    below explores interleavings, but a random seed can miss the reclaim branch
    entirely: with fencing disabled, the machine detected the sabotage in only
    1 of 3 seeds. A targeted property catches it on every run.
    """
    client, app, dsn = pg_app
    import psycopg
    from psycopg.rows import dict_row

    from tests.integration.test_ai_upgrade_receipts import TENANT, actor

    connection = psycopg.connect(dsn, row_factory=dict_row)
    connection.autocommit = True
    try:
        class_row = connection.execute(
            "SELECT id FROM classes WHERE tenant_id=%s LIMIT 1", (TENANT,)).fetchone()
        # Clear anything the seeded template or a previous example left behind so
        # claim() is deterministically about this test's job. A cancelled row must
        # also drop its lease token: the table enforces
        # CHECK((state='RUNNING') = (lease_token IS NOT NULL AND lease_until IS NOT NULL)).
        connection.execute(
            "UPDATE durable_jobs SET state='CANCELLED', lease_token=NULL, lease_until=NULL "
            "WHERE tenant_id=%s", (TENANT,))
        created = jobs.enqueue(connection, actor(), class_row["id"], "EXPORT", {"kind": "probe"})
        job_id = created["id"]

        earlier = jobs.claim(connection, TENANT, ["EXPORT"])
        assert earlier is not None, "no job was claimable"
        assert str(earlier["id"]) == job_id, "claim returned a different job than was enqueued"

        for round_number in range(attempts):
            connection.execute(
                "UPDATE durable_jobs SET lease_until = now() - interval '1 second' "
                "WHERE tenant_id=%s AND id=%s", (TENANT, job_id))
            current = jobs.claim(connection, TENANT, ["EXPORT"])
            assert current is not None, f"job was not reclaimable in round {round_number}"
            assert str(current["id"]) == job_id
            assert current["lease_token"] != earlier["lease_token"], (
                "a reclaim must issue a fresh lease token")
            with pytest.raises(DomainError) as error:
                jobs.fence(connection, earlier)
            assert error.value.code == "LEASE_LOST", (
                f"stale lease accepted in round {round_number}; fencing is broken")
            earlier = current

        row = connection.execute(
            "SELECT state, attempts FROM durable_jobs WHERE tenant_id=%s AND id=%s",
            (TENANT, job_id)).fetchone()
        assert row["state"] == "RUNNING"
        assert row["attempts"] == attempts + 1
    finally:
        connection.close()


class LeaseMachine(RuleBasedStateMachine):
    def __init__(self, connection, actor, class_id):
        super().__init__()
        self.c = connection
        self.actor = actor
        self.class_id = class_id
        self.held = {}
        self.claims = 0
        self.fences_lost = 0
        self.finished = set()

    def _claimable(self):
        for job_id, entry in self.held.items():
            if entry["snapshot"] is None and job_id not in self.finished:
                return job_id
        return None

    @rule()
    def enqueue(self):
        if len(self.held) >= 3:
            return
        created = jobs.enqueue(
            self.c, self.actor, self.class_id, "EXPORT", {"kind": "probe"})
        self.held[created["id"]] = {"snapshot": None}

    @rule()
    def claim(self):
        job = jobs.claim(self.c, self.actor.tenant_id, ["EXPORT"])
        if job is None:
            return
        job_id = str(job["id"])
        if job_id in self.held:
            self.held[job_id]["snapshot"] = job
            self.claims += 1

    @rule()
    def finish_running(self):
        for job_id, entry in self.held.items():
            if entry["snapshot"] is None or job_id in self.finished:
                continue
            try:
                jobs.finish(self.c, entry["snapshot"], "READY")
            except DomainError as error:
                assert error.code == "LEASE_LOST", error.code
                self.fences_lost += 1
                return
            self.finished.add(job_id)
            return

    @rule()
    def expire_and_reclaim(self):
        """Force lease expiry, let another worker claim, and fence the stale one."""
        for job_id, entry in self.held.items():
            if entry["snapshot"] is None:
                continue
            self.c.execute(
                "UPDATE durable_jobs SET lease_until = now() - interval '1 second' "
                "WHERE tenant_id=%s AND id=%s", (self.actor.tenant_id, job_id))
            second = jobs.claim(self.c, self.actor.tenant_id, ["EXPORT"])
            if second is None or str(second["id"]) != job_id:
                return
            try:
                jobs.fence(self.c, entry["snapshot"])
            except DomainError as error:
                assert error.code == "LEASE_LOST", error.code
                self.fences_lost += 1
            else:
                raise AssertionError(
                    f"stale snapshot for {job_id} was accepted after a reclaim")
            self.held[job_id]["snapshot"] = second
            return

    @rule()
    def cancel(self):
        for job_id, entry in self.held.items():
            if entry["snapshot"] is None:
                continue
            try:
                jobs.cancel(self.c, self.actor.tenant_id, job_id)
            except DomainError as error:
                assert error.code in {"JOB_STATE", "NOT_FOUND"}, error.code
            return

    @invariant()
    def a_finished_job_is_never_running(self):
        if not self.finished:
            return
        rows = self.c.execute(
            "SELECT id, state FROM durable_jobs WHERE tenant_id=%s",
            (self.actor.tenant_id,)).fetchall()
        for row in rows:
            if str(row["id"]) in self.finished:
                assert row["state"] != "RUNNING", f"{row['id']} finished but is RUNNING"

    @invariant()
    def attempts_never_exceed_the_cap(self):
        rows = self.c.execute(
            "SELECT attempts FROM durable_jobs WHERE tenant_id=%s",
            (self.actor.tenant_id,)).fetchall()
        for row in rows:
            assert row["attempts"] <= jobs.MAX_ATTEMPTS


def test_lease_state_machine(pg_app):
    client, app, dsn = pg_app
    import psycopg
    from hypothesis.stateful import run_state_machine_as_test
    from psycopg.rows import dict_row

    from tests.integration.test_ai_upgrade_receipts import TENANT, actor

    connection = psycopg.connect(dsn, row_factory=dict_row)
    connection.autocommit = True
    try:
        class_row = connection.execute(
            "SELECT id FROM classes WHERE tenant_id=%s LIMIT 1", (TENANT,)).fetchone()
        assert class_row is not None, "seeded template must contain a class for this tenant"
        connection.execute(
            "UPDATE durable_jobs SET state='CANCELLED', lease_token=NULL, lease_until=NULL WHERE tenant_id=%s",
            (TENANT,))
        run_state_machine_as_test(
            lambda: LeaseMachine(connection, actor(), class_row["id"]), settings=SETTINGS)
    finally:
        connection.close()
