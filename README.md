# ExtractAI

ExtractAI turns pasted text and text-based documents into structured records with source evidence. It is Project 05/25 of the 90-Day AI Engineering Challenge, focused on information extraction and validation in a local, single-user workflow.

A team processing invoices or onboarding forms needs to know which value was extracted, where it came from, and who corrected it. ExtractAI preserves that distinction with versioned schemas, evidence spans, deterministic checks, and review history.

## Run locally

Install Python 3.12, Node 24, and uv. From the repository root:

```bash
UV_CACHE_DIR="$PWD/.cache/uv" uv sync --python 3.12 --locked
UV_CACHE_DIR="$PWD/.cache/uv" uv pip install 'https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl'
.venv/bin/alembic upgrade head
.venv/bin/uvicorn backend.extractai.api:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
npm --prefix frontend ci --cache "$PWD/.cache/npm"
npm --prefix frontend run dev -- --host 127.0.0.1
```

Open [the workspace](http://127.0.0.1:5173/) or [API documentation](http://127.0.0.1:8000/docs). From the overview, select **Open extraction workspace**, then **Load sample** and **Run extraction**. Select a result to inspect its evidence. Review any issues, approve the record, then export JSON or CSV.

## How it works

```mermaid
flowchart LR
    UI[React workspace] --> API[FastAPI]
    API --> Ingest[Text and PDF ingestion]
    Ingest --> Engine[Rules, spaCy, LLM or hybrid]
    Schema[Immutable schema version] --> Engine
    Engine --> Normalize[Normalize candidates]
    Normalize --> Checks[Schema, business and evidence checks]
    Checks --> Review[Review and export]
    API <--> DB[(SQLite)]
    Checks --> Evaluate[Labeled evaluation]
```

- **Ingest.** Paste text or upload UTF-8 TXT and text-based PDFs. PyMuPDF extracts searchable text, and the backend retains page boundaries.
- **Extract.** Custom schemas and three templates support rules, pretrained spaCy NER, a deterministic mock, optional local Ollama, and hybrid runs.
- **Validate.** Check JSON structure, field types and formats, conditional requirements, cross-field invariants, and evidence offsets separately.
- **Review.** Inspect competing candidates, correct values, record reasons, and approve a validated record. Prior results and reviews persist in SQLite.
- **Evaluate.** Compare methods on 21 labeled synthetic cases. Inspect errors, review coverage and latency, and export evaluation output.

The frontend uses React, TypeScript, Vite, TanStack Query, React Hook Form, Zod, Lucide, and responsive CSS. The backend uses FastAPI, Pydantic, SQLAlchemy, Alembic, JSON Schema, PyMuPDF, and spaCy. See [Architecture](ARCHITECTURE.md) and [Running instructions](RUNNING_INSTRUCTIONS.md) for details.

## Screenshots

![Synthetic invoice extraction with highlighted evidence and field review](docs/screenshots/extraction-review.png)

See the [evaluation dashboard screenshot](docs/screenshots/evaluation.png).

## Evaluation and tests

```bash
.venv/bin/python -m experiments.run
.venv/bin/python -m backend.extractai.evaluation
.venv/bin/python -m pytest -q
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend run test:e2e
```

The deterministic mock uses the rules as a fixture generator, so its results do not measure LLM quality. The spaCy extraction run measures actual CPU inference and the application's mapping of spans to schema fields. On the 21 synthetic cases, rules reached 93.0% micro F1 and the local Ollama Qwen model reached 47.7% with 100% JSON parsing success. See [Evaluation report](EVALUATION_REPORT.md) for scores, failure modes, timing, and verification limits.

## Learning and design

- [AI concepts](AI_CONCEPTS.md) and [NLP fundamentals](NLP_FUNDAMENTALS.md)
- [Structured outputs](STRUCTURED_OUTPUTS.md) and [Validation rules](VALIDATION_RULES.md)
- [Extraction architecture](EXTRACTION_ARCHITECTURE.md) and [Learning notes](LEARNING_NOTES.md)
- [Interview questions](docs/INTERVIEW_QUESTIONS.md) and [Project status](PROJECT_STATUS.md)

## Configuration and limits

The default SQLite file is `data/extractai.sqlite3`. Set `EXTRACTAI_DATABASE_URL` to use an isolated database URL. Custom PostgreSQL deployment requires a matching SQLAlchemy driver and verification. Set `EXTRACTAI_OLLAMA_MODEL` to opt in to a model already installed in local Ollama on `127.0.0.1:11434`. The frontend dev proxy target can be set with `EXTRACTAI_API_TARGET`. The runtime reads exported environment variables. See [.env.example](.env.example).

The MVP accepts 48,000 source characters, 5 MiB uploads, and PDFs up to 40 pages. It handles English-language synthetic records, bounded schema definitions, and a fixed structure for invoice line items. Span matching checks source occurrence and normalization. Semantic role assignment and real-world correctness require stronger evaluation or human review. Follow-on work includes OCR, broader format support, more robust field mapping, authentication, and production workload validation.
