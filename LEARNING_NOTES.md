# Learning notes

## Extraction and model experiments

The regex experiment found two plausible email candidates and declined to choose between them. The candidate list made the ambiguity visible. Running actual spaCy found a date and monetary span, and tagged a fictional organization as `PERSON`. This prompted a conservative field mapper that requires both an entity label and a role-specific source span. That design improves traceability at the cost of recall.

Prompt variants produce different input lengths. Character counts in the prompt-building exercise are estimates of request size. Token counts come from Ollama’s reported input and output counts when available. The mock uses rule-based fixture generation, so it is appropriate for validating orchestration and error handling. It provides no independent comparison of model quality.

## Validation and normalization observations

The experiments preserved zero and false as present values, rejected an impossible date, and flagged the day/month order of `03/04/2026`. The business-rule experiment caught salary and conditional failures after schema checks. A fabricated offset or modified quote failed deterministic evidence matching. A passage containing an unrelated amount returned passage-only.

A role-mapping regression appeared in a rule experiment, where a simple date pattern populated both a joining date and an unrelated contract end date. The revised rule path now requires an explicit label for date fields. The labeled data still exposes cases where this choice leaves a perfectly valid prose date missing.

## Evaluation and engineering

Extraction results distinguish original values from reviewed ones. Machine evaluation uses the original output so it reflects engine behavior. Exact-match results use canonical values and keep evidence checks separate from factual correctness. Synthetic scenarios include a conflicting total, malformed email, conditional requirements, Indian currency grouping, and instructions embedded in a document.

The first browser test exposed a race between templates and schemas loading into an empty SQLite database. Template initialization now has a process-local lock. A production deployment with multiple API workers should seed templates during migrations or use database-native idempotent inserts.

Study next: independent holdout annotation, multiple annotator agreement, semantic evidence scoring, measured workload sizing, and calibration using reference labels. See [Evaluation report](EVALUATION_REPORT.md) for measured outcomes.

In the [live prompt experiment](docs/PROMPT_EXPERIMENT.md), JSON mode returned a valid JSON object with the wrong top-level structure. Schema guidance in the prompt returned the right structure and extracted an incomplete name. The source span check passed because the shortened name occurred in the source.
