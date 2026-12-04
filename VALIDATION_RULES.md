# Validation rules

| Layer | Responsibility | Example |
|---|---|---|
| JSON syntax | Parse and bound the raw response object, rejecting duplicate or unexpected keys. | A truncated object fails before candidate reconciliation. |
| Record schema | Check allowed fields, scalar types, enums, ranges, lengths, and invoice item shape. | A missing required invoice number fails its schema check. |
| Field constraints | Check supported formats and run regex with a fixed timeout. | An impossible calendar date or invalid phone format fails. |
| Conditional requirement | Evaluate a declarative predicate on another field. | Contract employment requires an end date. |
| Cross-field check | Compare compatible dates or numbers and sum monetary terms with `Decimal`. | Payment due date follows invoice date and total equals subtotal plus tax. |
| Evidence | Check quote bounds and slice equality, then compare canonicalized values where applicable. | `₹5,000` supports normalized amount `5000`. |
| Human review | Resolve uncertain fields with a recorded action and review reason. | A reviewer adjudicates two different invoice totals. |

A missing or null mandatory value produces an error. Empty input normalizes to missing. Boolean `false` and numeric zero are present. Optional values may be absent or null. A reviewer can mark an optional field not applicable, while mandatory and triggered conditional checks still apply.

The condition vocabulary includes equals, not equals, exists, greater than, less than, and in. Configured business rules support ordered comparison and sum equality for distinct named fields. Business and conditional rules are stored in the ExtractAI definition alongside the generated JSON Schema. Schema-only import reconstructs supported property shape, required flags, and supported constraints. Use the full definition to preserve validation policy and extraction metadata.

Unknown currency symbols such as an unqualified dollar sign are flagged. Date formats accept ISO dates and English month names. Ambiguous numeric dates require a schema format. Percentage numeric inputs are stored as whole percentages. Case mapping is explicit, and no default value is inserted for an absent field.

The inspector shows evidence, status, and separate validation checks. Unsupported evidence produces a warning. Invalid values, conflicts, unmet requirements, and rule failures block record approval until resolved. A correction that does not appear verbatim in the source remains a human decision in the audit history. CSV export prefixes untrusted formula-like text with a quote and serializes nested line items as JSON in a cell. Approved exports require record approval.
