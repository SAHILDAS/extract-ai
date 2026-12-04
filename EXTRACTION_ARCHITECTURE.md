# Extraction architecture

1. Read pasted text, UTF-8 TXT, or searchable PDF. Keep canonical characters and PDF page boundaries. A PDF parser can recover text in an order that differs from a viewer’s layout, so complex table recovery remains a separate task.
2. Resolve the immutable schema version. Match explicit line labels and aliases, apply bounded format patterns, or run the pretrained spaCy entity recognizer. The NER mapper requires a label-compatible entity within a known candidate span to assign a field.
3. Build a model request with field definitions, expected missing behavior, and a separate source-data value. The mock emits model-shaped JSON from deterministic candidates. The local Ollama adapter submits a provider-native schema and checks the response envelope and candidates. Warnings accompany failed or partial results.
4. Preserve candidates and their origins. Normalize each candidate and compare normalized values. Agreement is stored, difficult conflicts abstain, and evidence determines which representation is preferable when equivalent values agree.
5. Validate the record and keep all field issues. A candidate can have syntax, schema, and business-rule success while requiring evidence review.
6. Revalidate after a correction. Persist original and current snapshots and identify who made the change. Export the draft or approved variant explicitly.
7. Compare extraction outputs to labeled data before review. A failure record preserves expected and actual values, evidence states, and validation issues. Root causes can include input format, missing source context, candidate selection, normalization, or provider behavior.

## Source and model boundaries

Uploads are size- and page-bounded. TXT is decoded as UTF-8. PDF bytes are parsed in memory. React renders source and evidence as text. The LLM path passes source as untrusted data, requests evidence quotes, checks the returned shape, and disallows arbitrary field keys. These controls constrain output and catch observable mismatches. Embedded instructions can still influence a real model's field choices.

When several copies of an LLM-provided quote appear, the parser abstains from asserting an exact offset. A reviewer can inspect alternative candidates. Evidence matching checks occurrence and normalization, while semantic support can depend on who or what the source passage describes.
