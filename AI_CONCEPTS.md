# AI concepts in ExtractAI

Each section links a practical case to the implementation and to interview questions.

## Information representation and extraction

**In plain terms.** A JSON record organizes values by field. A label-value invoice is semi-structured, and a paragraph is unstructured. Extraction turns source information into named values that a program can use.

**Technically.** Retrieval finds candidate material. Classification assigns a class to a document or text segment. Entity extraction finds spans, attribute extraction finds properties, relationship extraction connects entities, and key-value extraction maps a label to a value. Entity linking connects a mention to a known identity. Entity resolution decides when records refer to the same entity.

**Example.** The line `Supplier: Aster Demo Studio` lets a rule extract the supplier attribute and retain a source span. Resolving that name to a vendor record would require a separate identity mapping step.

**Implementation.** [Domain functions](backend/extractai/domain.py) match labels and preserve candidates. The user selects an extraction schema. Schema matching does not imply document classification.

**Common mistake.** Treating an inference as a quoted field. A request to “fix it today” may sound urgent, but priority remains missing if the source has no explicit priority and the schema only permits direct extraction.

**Interview practice.** Questions 1–8.

## NLP and span prediction

**In plain terms.** An NER model highlights probable names, dates, and places. Each highlight still needs context before it can populate a field.

**Technically.** Tokenization and boundaries define span coordinates. A model predicts token or span labels, which vary across datasets. Positional and contextual features help the model resolve ambiguity, but a generic label such as `ORG` does not identify a business relationship.

**Example.** One invoice can contain supplier and customer organizations. An `ORG` prediction alone leaves the field assignment underdetermined.

**Implementation.** The [spaCy strategy](backend/extractai/engines.py) records entity label, sentence, and half-open character offsets, then intersects compatible entity predictions with role-specific spans.

**Common mistake.** Counting token-level hits as correct entity-level boundaries or attributing mapper recall to the pretrained model alone.

**Interview practice.** Questions 9–20 and 45.

## Language models and structured generation

**In plain terms.** Give the model a task, a source, and a form to fill. Validate the returned form before using its values.

**Technically.** Zero-shot prompting provides task instructions, few-shot adds demonstrations, and schema-guided extraction states field semantics and output structure. A provider can constrain allowed output tokens with a schema or JSON grammar. Tool-shaped responses also provide structured arguments. Accuracy depends on extracting source-supported values.

**Example.** Both `{"total":5900}` and `{"total":9500}` can satisfy the same numeric constraint, while only one may be supported by the document.

**Implementation.** [Model request construction and parsing](backend/extractai/engines.py) use distinct prompt and source data, native Ollama output formatting, bounded response checks, and visible fallbacks. The mock uses deterministic rule-derived fixtures.

**Common mistake.** Presenting mock output as actual model evaluation or assuming a provider’s schema subset matches the full application schema dialect.

**Interview practice.** Questions 21–32.

## Validation, provenance, and uncertainty

**In plain terms.** A field can look correct, contain a number, and come from a source sentence while still referring to the wrong thing.

**Technically.** API request models type-check transport payloads. JSON Schema describes the normalized record. The database enforces persistence constraints. Deterministic business rules verify relationships. Evidence offsets prove occurrence. Human or labeled semantic review determines whether the occurrence supports the target role. Empirical calibration requires labeled predictions and evaluates whether stated confidence corresponds to observed frequency.

**Example.** A supplier name used as the buyer can pass schema checks, have matching source offsets, and still fail a labeled comparison. Two methods agreeing increases observed consistency without independently establishing the correct role.

**Implementation.** [Validation and assessment](backend/extractai/domain.py) store separate schema, business, evidence, and review states. Invalid or conflicting candidates are surfaced for abstention or correction. No calibrated probability is synthesized.

**Common mistake.** Combining validation, evidence availability, and model agreement into an unlabeled confidence percentage.

**Interview practice.** Questions 33–47.

## Normalization and evaluation

**In plain terms.** Standardize representations and compare them against a reference that was labeled independently of the output.

**Technically.** Canonicalize dates, currencies, and numbers with configured formats and decimal arithmetic. Preserve the original and distinguish zero, false, null, absent, and a review decision of not applicable. Raw exact match compares literal representations. Normalized exact match compares canonical values. Micro metrics pool individual decisions, and macro metrics average defined per-field metrics.

**Example.** `₹1,25,000.50` becomes `125000.50`, while `03/04/2026` requires a configured interpretation. Predicting an incorrect invoice total counts as a false positive for the reported value and a false negative for the missing correct one.

**Implementation.** [Normalization](backend/extractai/domain.py) preserves candidates. The [evaluation runner](backend/extractai/evaluation.py) reports exact matching, field-level scores, missing-value accuracy, and evidence metrics separately.

**Common mistake.** Claiming a normalization improvement changed the underlying span prediction or allowing many empty optional fields to hide poor recall.

**Interview practice.** Questions 48–60.

## Applying normalization safely

| Example | Interpretation and implementation |
|---|---|
| `+1 (202) 555-0169` | A supported phone format normalizes to `+12025550169`. ExtractAI preserves an explicit country prefix and avoids guessing one. |
| `18%` | Numeric parsing stores 18 whole percentage points. A downstream fraction would be 0.18 under an explicit conversion contract. |
| `Full Time` | The enum mapper compares case and separators against configured allowed values, then emits `FULL_TIME`. Unrecognized labels remain invalid. |
| `  Aster   Demo ` | Whitespace and Unicode normalization improve comparison. Identifier casing remains as written unless configured explicitly. |
| `7 Sample Rd, Apt 2` | A whitespace rule can clean the string. Canonical postal addresses require geographic and postal context that the MVP does not consult. |
| `2.5 kg` | A unit-aware schema could store original units and convert to 2500 g using a declared mapping. The current numeric field flags unrecognized trailing units. |
