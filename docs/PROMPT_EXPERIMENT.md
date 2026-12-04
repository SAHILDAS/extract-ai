# Live structured-output experiment

The same fictional employment source and three target fields were sent to the local Ollama model `qwen3:1.7b`. Expected values were `Mira Example`, `SYN-E-317`, and `2026-03-15`. Times are wall-clock measurements for one run of each configuration on the CPU. Tokens are provider-reported.

| Configuration | Valid JSON | Accepted candidate shape | Value outcome | Input / output tokens | Time |
|---|---|---|---|---:|---:|
| Plain prose | No | No | Readable prose contained the values | 175 / 63 | 4.52 s |
| Zero-shot JSON request | Yes | No | Returned a top-level `fields` array | 190 / 180 | 10.46 s |
| Few-shot JSON request | Yes | No | Returned a top-level `fields` array | 239 / 194 | 10.15 s |
| Field descriptions | Yes | No | Returned schema-like metadata in a `fields` array | 429 / 403 | 23.32 s |
| Schema described in prompt | Yes | Yes | Shortened the name to `Mira` with matching literal evidence | 718 / 109 | 12.05 s |
| Provider JSON mode | Yes | No | Returned a top-level `fields` array | 190 / 180 | 8.78 s |
| Provider schema constraint | Yes | Yes | All three values matched and had source support | 718 / 111 | 6.08 s |

The response containing `Mira` passed the shape and lexical evidence checks, but missed the complete name. This is a field-boundary failure. The three correct fields on the constrained example describe one observation. The [21-case report](../EVALUATION_REPORT.md) gives broader coverage and shows how often the same model missed fields despite producing well-formed JSON.

Reproduce with `EXTRACTAI_OLLAMA_MODEL=qwen3:1.7b .venv/bin/python -m experiments.run --live` when the local service and model are available.
