# Enterprise Localization QA Multi-Agent Pipeline

Distributed **Google ADK + A2A** multi-agent pipeline that audits multilingual string bundles for **placeholder integrity**, **corporate glossary compliance**, **UI expansion budgets**, and **RTL/bidi safety**, enforced by a **Judge quality loop**.

Standardized on the **OpenAI-compatible LLM contract** (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`), defaulting to **Google Gemini** via its OpenAI-compatible endpoint.

## Architecture

```mermaid
flowchart LR
    UI["Web UI / SSE (8080)"] --> Orch["Orchestrator (8004)"]
    subgraph Loop["Quality Loop (max_iterations=3)"]
        Orch --> R["Researcher (8001) + L10n Validator Skill"]
        R --> J["L10n Judge (8002) + Pydantic Schema"]
        J --> E["EscalationChecker"]
        E -- "fail + feedback" --> R
    end
    E -- "pass" --> B["Builder (8003) + Report Validator Skill"]
    B --> Out["Localization QA Release Report"]
```

## Quickstart (Local)

```bash
cp .env.example .env
# Add your Gemini API key to LLM_API_KEY in .env
chmod +x run_local.sh
./run_local.sh
```

Open `http://localhost:8080`, click **Load Sample Bundle**, and run the QA audit.

## Quickstart (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

## OpenAI-Compatible Provider Switching

Change only `.env` — zero code changes:

| Provider | `LLM_BASE_URL` | `LLM_MODEL` |
|---|---|---|
| **Gemini (default)** | `https://generativelanguage.googleapis.com/v1beta/openai/` | `openai/gemini-2.5-flash` |
| **OpenAI** | `https://api.openai.com/v1` | `openai/gpt-4o-mini` |
| **Groq** | `https://api.groq.com/openai/v1` | `openai/llama-3.3-70b-versatile` |
| **OpenRouter** | `https://openrouter.ai/api/v1` | `openai/meta-llama/llama-3.3-70b-instruct:free` |

## Tests & CI

```bash
uv sync --extra dev
uv run ruff check .
uv run pytest -v
```

To run live LLM end-to-end pipeline evals against your configured provider:

```bash
RUN_LIVE_EVALS=1 uv run pytest -v tests/test_eval_e2e.py
```

## Contributing & Security

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Licensed under [MIT](LICENSE).
