# Initial development data card

- **Version:** dev-0.0.1; catalog demo-0.0.1.
- **Purpose:** initial engineering/model-selection prompts, not paper test data.
- **Origin:** synthetic examples created for this project; fictional products/policies.
- **Coverage:** 36 cases in 29 families; Roman Urdu, mixed language, one English
  language-switch case and one Urdu-script example. Categories include descriptive
  retrieval, exact SKU, policies, commercial facts, ambiguity, missing evidence,
  negation, isolation, unauthorized edits, handover and premature confirmation.
- **Annotation:** draft/unreviewed. No human review, adjudication or reliability
  measurement has occurred. Candidate relevance sets are not exhaustive ground truth.
- **Permissions/privacy:** no real customer conversations, images, contacts or
  order details. No external dataset has been imported. Decide distribution terms
  and verify rights before adding third-party material.
- **Splits:** all development. No training/fine-tuning or held-out test set exists.
- **Limitations:** small fictional catalog, narrow clothing domain, synthetic
  phrasing, limited Urdu coverage, no naturally collected errors or population claim.
- **Next:** fluent review, full annotation schema, separate held-out families and
  versioned frozen manifests before comparative experiments.

See [protocol](protocol.md), [dataset](datasets/development.json) and
[manifest](experiment_manifest.json).
