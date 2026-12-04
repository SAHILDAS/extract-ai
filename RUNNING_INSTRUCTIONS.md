# Running ExtractAI

## Native development

Use a terminal at the project root. If Node is installed with nvm, load nvm and select Node 24 first.

```bash
node --version
npm --version
uv --version
python3.12 --version
UV_CACHE_DIR="$PWD/.cache/uv" uv sync --locked --python 3.12
UV_CACHE_DIR="$PWD/.cache/uv" uv pip install 'https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl'
npm --prefix frontend ci --cache "$PWD/.cache/npm"
.venv/bin/alembic upgrade head
```

uv creates `.venv`. Install the small spaCy model after synchronization. If Python 3.12 is unavailable, install a managed copy within the workspace:

```bash
UV_CACHE_DIR="$PWD/.cache/uv" UV_PYTHON_INSTALL_DIR="$PWD/.cache/python" uv python install 3.12 --no-bin
UV_CACHE_DIR="$PWD/.cache/uv" UV_PYTHON_INSTALL_DIR="$PWD/.cache/python" uv sync --locked --python 3.12
```

Use the local SQLite database by default, or export `EXTRACTAI_DATABASE_URL=sqlite:///./data/my-extractai.sqlite3` before migrating and starting the API. Use localhost for the API and UI.

```bash
.venv/bin/uvicorn backend.extractai.api:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
npm --prefix frontend run dev -- --host 127.0.0.1 --strictPort
```

Visit [UI](http://127.0.0.1:5173/) and [OpenAPI](http://127.0.0.1:8000/docs). Choose Invoice information, load the synthetic sample, and select Rule-based or the simulated mock under LLM extraction. Try Hybrid to run all three strategy paths.

## Optional real model

With Ollama installed and an appropriate model already present, use the local CLI to start Ollama and check available models.

```bash
ollama serve
```

In the backend terminal:

```bash
ollama list
export EXTRACTAI_OLLAMA_MODEL=qwen3:1.7b
.venv/bin/uvicorn backend.extractai.api:app --host 127.0.0.1 --port 8000
```

Select **Ollama · local** in the UI after restarting the API. For clean comparisons, use synthetic inputs and inspect the result warnings. For experimentation with a cloud provider, a separate approved adapter and backend-managed credentials would be needed.

## Verification and evaluation

```bash
.venv/bin/ruff check backend migrations experiments tests
.venv/bin/python -m pytest -q
.venv/bin/python -m experiments.run
.venv/bin/python -m backend.extractai.evaluation --method all --output data/evaluation-results.json
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend exec -- playwright install chromium
npm --prefix frontend run test:e2e
```

When Chrome is already available, run browser tests with `EXTRACTAI_TEST_CHROME=/usr/bin/google-chrome npm --prefix frontend run test:e2e`. Browser tests start isolated services on ports 5178 and 8008. Evaluate real Ollama only after configuration with `.venv/bin/python -m experiments.run --live` or `.venv/bin/python -m backend.extractai.evaluation --method llm --provider ollama --output data/ollama-evaluation.json`.

## Container startup

```bash
docker compose config
docker compose up --build
```

The container serves both UI and API at [port 8000](http://127.0.0.1:8000/) and stores SQLite in a named volume. The startup command runs migrations. This configuration uses local deterministic strategies and the mock. An Ollama service on the host requires a separately configured local transport or a deliberate container networking change.

## Troubleshooting

| Symptom | Check |
|---|---|
| API reports a database error | Check the database URL and run the Alembic migration with the same environment as the server. |
| NER model unavailable | Install the model wheel with the active project environment and restart the backend. |
| Ollama disabled or unavailable | Check the local service and the exported model name. Rules are available as fallback for failed LLM runs. |
| PDF has no extractable text | Use a text-based version or paste extracted text. OCR is deferred. |
| Port already in use | Stop an existing process you own or use a free port. For a changed backend port, configure `EXTRACTAI_API_TARGET` before starting Vite. |
| Browser tests cannot start the services | Check fixed test port availability, Chrome availability, and permission to bind loopback sockets. |
