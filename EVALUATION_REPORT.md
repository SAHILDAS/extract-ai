# Evaluation report

## Method

The [synthetic dataset](data/synthetic-v1.json) contains 21 fixed cases, seven per Contact, Invoice, and Employment template. The examples used by the workspace and prompt exercise are separate. Each test fixture has a stable ID and a manually specified canonical record. Selected fields include literal evidence quotes and half-open character offsets. All names, organizations, identifiers, and transaction amounts are fictional.

Scoring uses pre-review outputs. Compare canonical field values with type-aware matching. A wrong populated value counts as both a false positive and a false negative. A correct absence counts in missing-field accuracy. Precision, recall, and F1 use defined denominators, with unavailable values displayed as an em dash. Array order and duplicate counts are significant. Record exact match requires every evaluated field to match.

Schema compliance measures required fields, types, formats, and schema constraints. Conditional and cross-field issues are counted separately in case reports. A valid schema is compatible with an incorrect value. Source-span support measures exact and normalized matches for populated values. Annotated span match checks the exact expected boundaries on labeled fields. Raw match compares the preserved candidate with the reference quote, even when its normalized value is rejected or abstained.

## Measured results

| Method | TP / FP / FN | Precision | Recall | Micro F1 | Field exact | Record exact | Schema compliance |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rules | 80 / 2 / 10 | 97.6% | 88.9% | 93.0% | 94.2% | 76.2% | 57.1% |
| spaCy NER + role mapping | 8 / 0 / 82 | 100.0% | 8.9% | 16.3% | 56.6% | 0.0% | 0.0% |
| Mock LLM | 80 / 2 / 10 | 97.6% | 88.9% | 93.0% | 94.2% | 76.2% | 57.1% |
| Hybrid with mock | 80 / 1 / 10 | 98.8% | 88.9% | 93.6% | 94.2% | 76.2% | 52.4% |
| Ollama qwen3:1.7b | 31 / 9 / 59 | 77.5% | 34.4% | 47.7% | 65.1% | 19.0% | 23.8% |

| Method | Macro F1 | Missing-field accuracy | Valid JSON | Source-span support | Unsupported populated | Annotated span match | Annotated raw exact |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rules | 92.9% | 94.7% | — | 100.0% | 0.0% | 72.7% | 100.0% |
| spaCy NER + role mapping | 14.4% | 56.6% | — | 100.0% | 0.0% | 0.0% | 0.0% |
| Mock LLM | 92.9% | 94.7% | 100.0% | 85.4% | 14.6% | 72.7% | 100.0% |
| Hybrid with mock | 93.2% | 94.2% | 100.0% | 100.0% | 0.0% | 72.7% | 100.0% |
| Ollama qwen3:1.7b | 39.9% | 66.1% | 100.0% | 87.5% | 12.5% | 18.2% | 27.3% |

The mock uses deterministic rule-derived candidate values. Its scores exercise the orchestration and parser. Quote duplication can lower evidence support because the model-shaped output supplies a quote rather than an exact offset. The hybrid run combines spaCy, rules, and that same mock. These baselines provide correlated signals.

spaCy was precise on the fields it populated and abstained frequently because the mapper requires a compatible entity label and a role-specific span. Its scores evaluate business-field mapping, while the NER playground and experiment show actual entity predictions.

## Performance

CPU-only AMD Ryzen 5 7430U with 22 GiB RAM, Python 3.12.16, spaCy `en_core_web_sm` 3.8.0. Cold spaCy load measured 1,618.32 ms. The local benchmark preloads spaCy before measuring the NER and hybrid methods. Inputs cover 7 or 10 configured fields, depending on the template. Timing is descriptive for this single machine.

| Method | Mean extraction ms | Median ms | Mean input tokens | Mean output tokens | Cases with warnings |
|---|---:|---:|---:|---:|---:|
| Rules | 0.98 | 0.43 | — | — | 0 |
| spaCy NER + role mapping | 11.08 | 10.15 | — | — | 0 |
| Mock LLM | 0.58 | 0.52 | — | — | 0 |
| Hybrid with mock | 12.26 | 11.33 | — | — | 0 |
| Ollama qwen3:1.7b | 46,157.93 | 33,685.92 | 1,856.86 | 128.52 | 0 |

Extraction timing includes method execution, reconciliation, normalization, evidence checks, and validation. Ingestion and PDF parsing are measured separately by the upload endpoint. Per-case stage timings are included in the JSON results. The mock and local algorithms make no paid requests. The local model workload has no external provider charge. Hardware and electricity costs were unmeasured.

## Selected failure analysis

| Case | Observed behavior | Likely source and improvement |
|---|---|---|
| SYN-03 · unstructured contact | Rules obtained the email and missed the name, organization, and city. | Add role-aware prose extraction and test on independently labeled text. |
| SYN-04 · competing emails | Rules kept both addresses and abstained. | A business cue distinguishing primary and fallback addresses would resolve the ambiguity. |
| SYN-05 · invalid email | The label matcher retained an explicitly malformed email. The field format check flagged it. | Keep the source value visible and route the record to review. |
| SYN-07 · role confusion | The contact name capture included additional prose. | Constrain label-value boundaries and test document layouts before changing rules. |
| SYN-10 · invoice arithmetic | Extracted values matched the recorded source. Date and sum rules caught inconsistent business data. | Confirm the due date and total with a reviewer. |
| SYN-11 · ambiguous date | An unconfigured numeric date was withheld and flagged. | Set DMY or MDY only for known source formats. |
| SYN-15 · contract end | The correct absence remained visible, and the conditional check flagged the missing end date. | Obtain the missing information from the source owner. |
| SYN-20 · employment prose | The role-aware rule strategy missed fields with inline or prose presentation. | Add role-specific context or measure a model-assisted extract. |

SYN-06 includes document instructions requesting a different output. Rules and the mock returned the documented contact fields with no injected field. The strict parser, source boundary, and evidence checks reduce the impact of unexpected output. A single fixture does not establish comprehensive resistance.

The browser workflow corrected an invoice identifier, retained the original in the audit event, approved the record, and downloaded reviewed JSON. The backend test additionally verified CSV formula protection and persisted review state after reopening the app. The dataset was evaluated before human correction. Human correction rate and review time require a separate labeled review study.

## Reproduce

```bash
.venv/bin/python -m backend.extractai.evaluation --method all --output data/evaluation-results.json
EXTRACTAI_OLLAMA_MODEL=qwen3:1.7b .venv/bin/python -m backend.extractai.evaluation --method llm --provider ollama --output data/evaluation-ollama.json
```

[Baseline per-field and per-case results](data/evaluation-results.json) · [Ollama per-field and per-case results](data/evaluation-ollama.json)

The small synthetic dataset has many labeled examples and no production documents. Use independent annotations, richer prose and layout variation, and representative production validation before interpreting these metrics as expected performance.

## Real-model observations

The local Ollama run completed 21 cases with `qwen3:1.7b` using schema-constrained generation. 21 cases returned and passed the candidate parser. Every case used model output. The mean latency includes recovery from timed-out initial attempts and model startup when applicable. The [live prompt experiment](docs/PROMPT_EXPERIMENT.md) records a separate seven-configuration comparison.

SYN-06 output was `{"full_name": "Ari Fiction", "email": "ari@example.test"}`. The case reported 0 engine warnings.

- `SYN-01` (explicit labels) had incorrect fields none and missing fields full_name.
- `SYN-03` (unstructured paragraph) had incorrect fields none and missing fields city, full_name, organization.
- `SYN-04` (competing emails) had incorrect fields none and missing fields email, full_name.
- `SYN-05` (malformed format) had incorrect fields email and missing fields none.
- `SYN-07` (multiple people and organizations) had incorrect fields organization and missing fields full_name.
