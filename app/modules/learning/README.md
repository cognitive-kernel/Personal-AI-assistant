# Learning module

A portable Learning package containing deterministic weighted concept-rubric validation and scoring, Persian/Arabic normalization, a versioned calibration fixture, and advisory semantic review with independent evaluator identity and private persistence.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `learning_module`.

## Scope

The module currently owns rubric scoring and advisory semantic-review storage. Curriculum orchestration, candidate workflows, task handlers, retrieval, the full learning API and UI remain in the Host and will be migrated separately. Semantic review reads a saved attempt through an injected provider and stores its result in this module's private database.

## Semantic review integration

The assessment review API accepts injected settings, model transport, and saved-attempt lookup ports through `learning_module.assessment_review.configure_runtime`. Its results are explicitly advisory and never alter deterministic scores. Review records are stored in the module-owned database configured by `LEARNING_MODULE_DB_PATH`.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `LEARNING_MODULE_DB_PATH` (default: `~/.learning/learning.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, fail-closed handling of untracked schema objects, exact schema-drift checks, and integrity/foreign-key validation. Existing databases are backed up and verified before a pending schema upgrade. It deliberately does not import the Storage module or any Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.


## Retained legacy knowledge reader

`retained_knowledge.get_retained_knowledge_item()` owns the read contract for retained legacy `knowledge_items` records. During the staged migration, Host injects the legacy Learning connection factory; the reader imports neither Host nor Experience. The table remains in the legacy Learning database until the Learning persistence cutover is completed.
