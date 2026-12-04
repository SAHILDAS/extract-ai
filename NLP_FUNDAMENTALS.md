# NLP fundamentals

| Concept | Plain-language intuition | Technical meaning and application |
|---|---|---|
| Tokenization | Split text into units. | spaCy produces word and punctuation tokens. A transformer can use subwords. Tokens and source character offsets need an explicit alignment. |
| Sentence segmentation | Locate sentence breaks. | ExtractAI uses spaCy's lightweight sentencizer for evidence context. Abbreviations and PDF line breaks can affect segmentation. |
| Part-of-speech tagging | Identify the grammatical category of a word. | A tagger predicts noun, verb, and similar token categories in context. It can help pattern extraction. ExtractAI excludes the tagger from runtime NER. |
| Stemming | Cut common affixes. | A lexical shortcut can produce nonwords. Avoid applying it to IDs or names that must remain exact. |
| Lemmatization | Map inflected words to dictionary forms. | Lemmas can support matching variants of verbs. The extractor preserves raw tokens and avoids lemmatization for source offsets. |
| Dependency parsing | Identify grammatical relations. | Subject/object arcs can help infer which organization supplies which product. The MVP uses explicit role cues instead of dependency relations. |
| Pattern matching and gazetteers | Capture known formats and names. | A regex extracts predictable strings. Gazetteers match entries from curated lists. Alias matching is used in ExtractAI, while entity linking remains a separate design. |
| CRF | Predict a consistent sequence of labels. | A linear-chain CRF scores label transitions and observation features jointly. It can decode the highest-scoring valid sequence with Viterbi. |
| BiLSTM | Read context from both directions. | Bidirectional recurrence combines preceding and following token context. A CRF can decode a sequence over the resulting representations. |
| Transformer token classification | Use attention to contextualize tokens. | BERT encodes context in both directions, typically over subwords. A token head predicts classes and the decoder aligns subword predictions to entity boundaries. |
| BIO and BILOU | Mark where an entity starts and ends. | BIO uses beginning, inside, and outside. BILOU adds last and unit-length tags, so a one-token entity can be labeled explicitly. |

Example using BIO tags: `Mira/B-PER Example/I-PER joined/O Aster/B-ORG Demo/I-ORG Studio/I-ORG`. A prediction covering only “Aster Demo” has a wrong boundary under exact span scoring. In ExtractAI, listing the source span and the sentence exposes such differences.

spaCy `en_core_web_sm` is the actual CPU inference model. The NER explorer renders model output for people, organizations, location labels such as GPE and LOC, dates, times, money, percentages, and quantities when predicted. Product labels depend on the model and context. Business fields such as invoice number and employee ID often require a label, rule, or domain-specific model.

The measured model mislabeled “Aster Demo Studio” as a person in a synthetic sentence. It labeled “Pune” as `LOC` in that same experiment. In a schema, supplier, employer, and customer are separate roles even when the appropriate general entity label is the same. Nested entities create an additional challenge when the model produces a single non-overlapping span layer.

Common mistakes include assuming tokenization is identical across models, comparing boundaries without aligning offsets, and evaluating only easy entities. Practice questions 9–20, 45, and 54 in [Interview questions](docs/INTERVIEW_QUESTIONS.md) revisit these cases.
