# ExtractAI interview questions

## Foundations

1. **What is information extraction?** Converting source mentions and relationships into a predefined structured representation.
2. **How does extraction differ from information retrieval?** Retrieval locates relevant material. Extraction selects values and relationships from that material for a structured record.
3. **What makes an invoice semi-structured?** It has recognizable labels, tables, and recurring sections, but the physical layout and wording can vary.
4. **What is the distinction between extraction and inference?** Extraction records information explicitly supported by source evidence. Inference derives a new conclusion from the source and should have a separate origin marker.
5. **What is an attribute versus a relationship?** “Amount is 5900” describes a record property. “Company A paid Company B” connects two entities through a relation.
6. **How does classification fit into extraction?** Classification can route a document to an appropriate schema. Extraction fills that schema with the document's values.
7. **How do entity linking and resolution differ?** Linking maps a name to a known identity. Resolution decides which mentions or records refer to the same identity, even in the absence of a canonical registry.
8. **When would you use key-value extraction?** When the document exposes explicit labels such as “Invoice number” or “Employee ID,” especially in recurring formats.
9. **What is NLP tokenization?** Dividing text into the units a model or rule processor consumes, which may be words, punctuation, or subwords.
10. **What is sentence segmentation?** Identifying sentence boundaries so a span can be interpreted or reviewed with nearby context.
11. **What do part-of-speech tags represent?** Contextual grammatical categories such as noun, adjective, or verb.
12. **How do stemming and lemmatization differ?** Stemming removes affixes using lexical rules. Lemmatization identifies a dictionary form with linguistic information.
13. **What is dependency parsing?** Predicting a syntactic graph whose arcs connect words and label relationships such as subject and object.
14. **What is NER?** Detecting text spans and assigning entity categories such as person, date, or organization.
15. **How do BIO and BILOU encode spans?** BIO marks beginning, inside, and outside. BILOU adds explicit last and single-token labels to distinguish more boundary states.
16. **Why might a CRF help a sequence labeler?** It scores label transitions and conditions the best output sequence on the input and neighboring labels.
17. **What does a bidirectional LSTM add?** It supplies context from before and after each token and can be paired with a sequence decoder.
18. **How is BERT used for NER?** A token-classification head labels contextual embeddings. Downstream code aligns subword predictions to source entity spans.
19. **What is a gazetteer?** A curated list of known entities or aliases used as a matching signal.
20. **When should you choose rules over an LLM?** When the source exposes stable formats and labels, deterministic performance, cost, and traceability favor rules.

## Structured generation and validation

21. **What is zero-shot extraction?** Providing a task and field instructions without an input/output demonstration.
22. **What is few-shot extraction?** Providing examples that teach the desired relation between input, values, formatting, and behavior when values are absent.
23. **How does schema guidance help?** It communicates which fields, types, and constraints matter, reducing ambiguity about the expected result.
24. **What is constrained decoding?** A generation mechanism that blocks output tokens that would violate an allowed grammar or schema representation.
25. **What does JSON mode give you?** A provider-level syntax constraint where supported. Application validation still evaluates structure and content.
26. **Why can valid JSON contain wrong values?** Syntax validation checks serialization. It cannot establish whether the source contains the value or whether the value belongs to the field.
27. **How do function arguments differ from free-text output?** They arrive in a structured call envelope. Caller-side validation and authorization are still required before executing anything.
28. **What does JSON Schema define?** The allowable structure and values of a JSON instance, including property types, required keys, constraints, and nested shapes.
29. **What role does Pydantic play?** It validates application boundary objects using Python types and custom validators, and can emit JSON Schema for those models.
30. **How do API and database schemas differ?** API schemas define request and response data. Database schemas define stored representations, constraints, and relationships.
31. **What is the difference between optional and nullable?** Optional allows omission. Nullable allows an explicit null value. A schema may support either or both.
32. **What changes when a field is conditional?** A predicate on record values can require a target field for the applicable subset, such as a contract end date for contract employment.
33. **How do schema and business checks differ?** Schema checks field contracts. Business checks verify domain relationships such as subtotal plus tax equals the total.
34. **How would you handle user-defined validation logic?** Provide a bounded declarative vocabulary with checked field references and operator types. Avoid arbitrary executable expressions.
35. **What do you preserve during normalization?** The original value, normalized value, method, and supporting span so transformations can be audited.
36. **How do you normalize a date with ambiguous ordering?** Apply an explicit input format or ask for review. An unconfigured date such as 03/04/2026 has multiple valid interpretations.
37. **Why use decimal arithmetic for invoices?** Base-10 values retain exact decimal representations, so adding money avoids binary floating-point comparison artifacts.
38. **How do zero and false differ from missing?** Both are present values. Missing represents absence or a documented null-like state.
39. **How do you cross-check related dates?** Normalize them first, require compatible types, then check chronology with a deterministic rule.
40. **What can evidence offsets establish?** They identify a reproducible source slice. Determining that the slice supports a specific business role requires context.

## Experienced-engineer scenarios

41. **How do you handle two extracted totals?** Preserve both spans, use trusted role cues and constraints to distinguish them, and request review when ambiguity remains.
42. **How do you handle a model returning unsupported values?** Record them as candidates with failed evidence checks, review the underlying source, and track unsupported rates against labeled cases.
43. **What makes a confidence score calibrated?** Predictions labeled with probability p should be correct about p of the time over comparable held-out examples.
44. **Why is model-reported confidence insufficient?** The reported score may be generated text without a verified relationship to observed correctness on your domain.
45. **Why is NER not equivalent to business extraction?** The model predicts general span types. Field mapping must distinguish business roles such as customer versus supplier.
46. **How would you design a review workflow?** Show current values, raw output, provenance, and errors. Use explicit review actions, revalidation, revisions, and auditable prior values.
47. **How do you update a schema without corrupting history?** Store immutable versions, tie each extraction to its version, and rerun or migrate records explicitly.
48. **How are precision and recall calculated?** Precision is correct predictions divided by all predicted positives. Recall is correct predictions divided by all reference positives.
49. **How does one wrong value affect the counts?** It creates a false positive for the wrong prediction and a false negative for the expected value that was missed.
50. **What is F1?** The harmonic mean of precision and recall, which can be calculated as twice true positives divided by twice true positives plus false positives plus false negatives.
51. **How do micro and macro averaging differ?** Micro averaging pools field-level counts. Macro averaging gives each defined field metric equal weight.
52. **How would you evaluate 100 fields?** Report per-field coverage and scores, aggregate micro and macro metrics, stratify by importance, and inspect errors on rare but consequential fields.
53. **What does record-level exact match require?** Every evaluated field must match the reference under the documented missing, normalization, and array ordering policy.
54. **How do you evaluate entities?** Compare predicted span boundaries and entity labels against annotated entities. State whether partial overlaps get credit.
55. **Why track missing-field accuracy separately?** A system can abstain correctly where the source has no value. Correct abstentions are not positive extraction hits.
56. **How do you test hallucination resistance?** Include records with intentionally absent fields and irrelevant lookalike values. Measure unsupported or fabricated predictions against the annotated source.
57. **How do you handle prompt injection in a source document?** Place the document in an untrusted data boundary, constrain output shape, keep the model away from privileged actions, validate evidence, and test hostile fixtures.
58. **How do you keep source data private?** Use local parsing, configured provider consent, restricted logs, retention policies, and access controls for persisted records.
59. **How would you process one million documents a day?** Estimate throughput by document and model class, then use idempotent ingestion, queues, concurrency limits, CPU or GPU worker pools, metrics, and failure recovery. Validate the design under representative load.
60. **How would you reduce latency and cost?** Measure stages, reuse models and clients, limit inputs and outputs, apply cheap extraction where suitable, and evaluate the quality impact before changing provider usage.
61. **How do you compare multiple methods fairly?** Hold the schema, input cases, normalization, and scoring invariant and report provider or model details and fallback behavior with the scores.
62. **How would you validate evidence for a copied date?** Check the source offsets and normalize the quoted date. Then evaluate whether the surrounding language assigns it to the requested date field.
63. **How does a local MVP evolve into an enterprise system?** Add audited authentication, tenant boundaries, retention controls, encrypted storage, policy-aware model routing, traceable workloads, and measured capacity while keeping deterministic validation independent.
