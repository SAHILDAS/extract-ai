# Structured model outputs

| Mechanism | What it constrains | What ExtractAI still checks |
|---|---|---|
| Plain task instruction | Requests a useful text response. | Whether the result is even machine-readable. |
| Prompt-requested JSON | Adds an output instruction and possibly examples. | JSON syntax, duplicate keys, output shape, supported values, and evidence. |
| JSON mode | Uses a provider setting for JSON syntax where supported. | The requested field shape and meaning. |
| Schema-constrained generation | Uses a provider-supported schema format to restrict generation. | Provider errors, application constraints, business relationships, evidence, and truth. |
| Function calling | Returns model-selected function arguments in a structured envelope. | Argument validity and applicable authorization before any execution. ExtractAI calls no model-selected tools. |

[The experiment runner](experiments/run.py) builds variants from the same synthetic input and can call the configured Ollama model with an explicit live flag. The [response parser](backend/extractai/engines.py) keeps JSON syntax validity and candidate-shape validity distinct. A valid response can still be irrelevant or unsupported.

## Record schema versus response schema

The provider response schema asks for raw candidates and exact evidence quotes for each named field. The record schema uses application field types after normalization. It allows null for an optional field and forbids unexpected properties. For example, a raw quote can contain `15 March 2026` while the normalized record contains a date string `2026-03-15`.

Pydantic validates typed API inputs and declarative configuration. JSON Schema describes the field contract that can be previewed and exported. The SQL schema stores relational records and JSON snapshots. Conditional requirements and business relationships run in the application against normalized values. Required means a non-missing accepted value. An optional property can be absent or null. A conditional field becomes required when the configured predicate matches.

The teaching experiments cover simple scalar values, nested item rows, and unexpected or invalid model output. The application supports a fixed line-item schema as its nested use case. Definitions carry explicit metadata and preserve version history. Example values guide users and models. Missing values remain missing rather than receiving a generated default.

## Provider handling

The optional local Ollama adapter passes a JSON Schema to the API’s `format` field. The mock exercises the same parsing path with synthetic output. Bounded retries handle transport or selected transient errors. Malformed, truncated, or invalid responses retain the original where bounded and visibly fall back to rules for an LLM-only extraction. A field accepted by a reviewer retains its original model output and evidence metadata in history. [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)

A JSON Schema property such as `{"type":"string","enum":["INR","USD"],"default":"USD"}` describes an enumeration and a suggested default. Draft 2020-12 validation treats `default` as an annotation. ExtractAI keeps absent source data absent. A required property with a default annotation still needs a value in the record. Import rejects default annotations and other unsupported keywords so that import behavior stays predictable.

Other typical constraints include `minLength` for non-empty text, `minimum` for non-negative amounts, `pattern` for identifier format, `format: date` for an ISO date string, and `items` for array element validation. The invoice items structure combines an array and fixed nested objects. A standalone schema can express more complex conditions with `if`, `then`, and `else`. ExtractAI stores the restricted condition vocabulary separately for its UI and application validator.

The [live prompt experiment](docs/PROMPT_EXPERIMENT.md) reports Qwen results for seven prompting and output configurations.
