# Cloud Resource Evidence

A standalone Python package for extracting explicit, provenance-preserving cloud resource claims from supplied page text and evaluating whether candidate evidence is ready for a provider-specific adapter. It also provides a dry-run candidate planner. It does not fetch URLs, access accounts, provision resources, or authorize execution.

## Install

```bash
python -m pip install .
```

## Use

```python
from cloud_resource_evidence import extract_resource_claims, assess_candidate, build_selection_plan

claims = extract_resource_claims("compute.example.org", "Compute plan", "Free tier includes 2 vCPU and 8 GB RAM.")
# Extracted claims are observations, not verified provider guarantees. Bind only
# reviewed claims to current source content before policy assessment.
assessment = assess_candidate(candidate_record, accepted_claim_records)
assert assessment["execution_authorized"] is False

plan = build_selection_plan(candidate_records, requirements)
assert plan["execution_authorized"] is False
```

## Boundaries

- The extractor operates only on caller-supplied text and metadata; it performs no network access.
- Claims are observations, not verified provider guarantees, live availability, or account entitlements.
- The policy is evidence readiness only and always reports `execution_authorized=False`.
- The caller owns source retrieval, hashing, freshness, review, authentication, terms, region, and cost enforcement.
- The planner ranks reviewed candidates only; it never launches or authorizes remote execution.
- Provider execution is outside this package.

## Validate

```bash
python -m pip install '.[test]'
python -m pytest -q tests
python -m pip install build
python -m build --wheel
```
