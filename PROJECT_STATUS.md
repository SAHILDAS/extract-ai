# Project status

**Current milestone** · Local MVP complete

**Development date** · 4 December 2026

**Approval** · The approved scope covers all phases and local startup.

| Phase | Implemented | Main files |
|---|---|---|
| 0 | Environment inspection, local-only architecture, MVP scope, acceptance checks | Architecture and running instructions |
| 1 | Nine standalone exercises, lightweight English NER, normalization, evidence, and synthetic comparisons | `experiments/run.py`, `AI_CONCEPTS.md`, `NLP_FUNDAMENTALS.md`, `STRUCTURED_OUTPUTS.md` |
| 2 | FastAPI REST resources, SQLite/Alembic, custom and versioned schemas, three templates, TXT/PDF and pasted text | `backend/extractai/api.py`, `db.py`, `templates.py`, `migrations/` |
| 3 | Rules, actual spaCy NER, mock and Ollama adapter, hybrid candidate reconciliation, field normalization | `backend/extractai/domain.py`, `engines.py` |
| 4 | Validation, conditional and cross-field checks, evidence verification, reviews, revisions, and export | `backend/extractai/domain.py`, `engines.py`, `api.py` |
| 5 | Responsive workspace, schema builder, templates, NER inspector, review queue, history, evaluation, and learning view | `frontend/src/` |
| 6 | 21 labeled cases, benchmark runner, unit and integration tests, browser automation, Compose and CI | `data/`, `backend/extractai/evaluation.py`, `tests/`, `frontend/e2e/`, `Dockerfile`, `compose.yaml`, `.github/workflows/ci.yaml` |
| 7 | Portfolio README and screenshot, architecture and learning material, evaluation results, setup steps, 63 interview questions | `README.md`, `docs/screenshots/`, and root documentation |

## Development decisions

SQLite runs in the project directory. The verified interpreter is Python 3.12.16 managed within the workspace. The frontend uses responsive CSS and lightweight React components. Local Ollama is opt-in per extraction, and the deterministic mock remains the default LLM provider. Model and dependency data are independent of sibling repositories.

The durable SQLite file and browser fixtures are ignored. The standalone experiment recreates the educational outputs. Short-lived test instances use isolated SQLite files and loopback ports.

## Verification

- 29 backend tests passed, including actual NER and persistence across an application restart.
- Three Vitest tests and three Playwright workflows passed.
- Ruff, Alembic schema check, Vite production build, Docker image build, and container health/UI smoke checks passed.
- Native UI and backend were started at [port 5173](http://127.0.0.1:5173/) and [port 8000](http://127.0.0.1:8000/docs). API provider discovery confirmed the local Qwen model configuration.
- All 21 benchmark cases completed with the actual local Ollama model. Rules scored 93.0% micro F1 and Ollama scored 47.7%. The [evaluation report](EVALUATION_REPORT.md) and [live prompt experiment](docs/PROMPT_EXPERIMENT.md) contain measurements and limitations.

## Phase handoff

The standalone experiments validate the educational pipeline and separation of syntax, source support, and extraction quality. The API integration suite covers persistence, versioning, review, CSV sanitization, and evaluation. Browser checks cover mobile NER, a failed upload, field correction, approved export, and evaluation. The full-stack container build and migrations were checked separately.

Suggested commits if importing work by phase:

1. `feat: add standalone extraction and validation experiments`
2. `feat: persist versioned schemas and ingested documents`
3. `feat: integrate rule, spaCy and structured LLM extraction`
4. `feat: validate extracted records and audit reviewer corrections`
5. `feat: build the extraction and review workspace`
6. `test: benchmark synthetic extraction and verify containers`
7. `docs: publish extraction learning and evaluation material`

## Scope and follow-up

OCR, additional document formats, complex nested editing, non-local LLM providers, and production authentication and hosting are deferred. Git reports that the directory is not a repository even though a `.git` placeholder exists. Files are in the workspace, and the suggested commit message is `feat: build ExtractAI local structured extraction and review MVP`.

To resume, use [Running instructions](RUNNING_INSTRUCTIONS.md). The overview explains the project and its possible extensions. Open the extraction workspace to load the fictional invoice and run a complete extraction and review.
