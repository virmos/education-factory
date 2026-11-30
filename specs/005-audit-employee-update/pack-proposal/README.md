# Candidate Feature-Pack Source: Audit Employee Update HRE Isolation

This directory contains the reviewable human-authored semantic source definitions for the Reasonix feature pack `audit-employee-update`.

- `feature.yaml`: Root feature definition, requirement inventory, knowledge bindings, and review policies.
- `consumers/`: Human consumer definitions across API, web UI, export workers, and edge camera integrations.
- `journeys/`: Step-by-step user journeys for mutation, creation, listing, export, and side-effect quarantine.
- `scenarios/`: Discriminating scenarios with exact assertions, forbidden wrong behaviors, negative controls, and evidence standards.


## Current review / synchronization status

Revised 2026-09-07: 12 consumers, 8 journeys, 17 draft scenarios and 42
assertion obligations. All consumer/journey and requirement/oracle references
are structurally reconciled. No executable coverage is claimed.

Public canonical edit was attempted and rejected with
FEATURE_VALIDATION_FAILED:REQUIREMENT_UNCOVERED because all scenarios are draft.
The transaction left canonical source unchanged. Updating ER-referencing
scenarios first also rejects REQUIREMENT_MISSING. Do not activate unimplemented
scenarios or directly overwrite canonical files to bypass admission. The revised
candidate lives here until public draft-tree authoring can accept a complete
unadmitted graph, or the authorized implementation/admission workflow resolves
all prerequisites. Re-run feature edit --from this feature.yaml using the
registered workspace; then journey/scenario edits and public validate/audit.
