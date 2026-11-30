# Mất kết nối sau khi giáo viên sửa kết quả

The educational model retains two replicas, one fixed writer, sequential atomic
writes and explicit reconnect. It now presents a fictional teacher assessment
instead of only version counters. Each write increments the authoritative
version and alternates between two illustrative outcome labels. Repeated labels
do not collapse distinct versions.

One read action shows two hypothetical policies over the exact same snapshot:

| Condition | Confirm-latest policy (CP illustration) | Return-local policy (AP illustration) |
| --- | --- | --- |
| Connected | Return synchronized version | Return synchronized version |
| Isolated, no intervening write | Refuse; latest cannot be confirmed | Return local version, presently matching |
| Isolated, writer updated | Refuse with no returned value | Return old local version |
| Reconnected | Return writer version after reconciliation | Same writer version |

`compareReads` is pure and shared by the state-machine read operation and the
comparison display. Read history records both outcomes. Staleness compares
versions, including when the illustrative labels happen to match. Only the
omniscient simulation viewer knows that an isolated replica is stale; the UI
explicitly explains that the isolated machine cannot itself detect a new remote
write without communication.

There are no concurrent writers, elections, writer failures, clocks, persistent
storage or actual packet loss in this model. The write authority never changes.
Reconnect copies the writer's version; reset clears the in-memory scenario.
These assumptions are not evidence for the real application's deployment
consistency, availability or distributed failover. The controls make no server
calls and never change student records. Existing application transactions and
outbox behavior remain separate from this visualization.

E20 exhausts 7,776 five-action schedules, checking immutability, both policies and
reconciliation. Browser checks healthy/isolated-before-write/isolated-after-write,
matching-label-but-stale-version, healing, reset, exact displayed outcomes and
absence of server calls during the scenario. The paired result cards replace the
policy radio switch so users compare the same state without reconstructing it.
